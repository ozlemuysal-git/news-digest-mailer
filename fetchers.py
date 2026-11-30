"""Dedicated newspaper fetchers, normalizers, and article helpers."""

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import requests

REQUEST_HEADERS_BROWSER = {"User-Agent": "Mozilla/5.0"}
REQUEST_HEADERS_BOT = {"User-Agent": "news-digest-mailer/1.0 (+https://github.com)"}

_TAG_RE = re.compile(r"<[^>]+>")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_FIRST_P_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)


# --- Public helpers ---

def parse_pub_date(article):
    """Parse a normalized publication date for sorting. Missing dates sort last."""
    raw = article.get("pub_date") or article.get("published_date") or ""
    if not raw:
        return datetime.min.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_article_id(article):
    """Article id for articles that have _id or uri or url."""
    return article.get("_id") or article.get("uri") or article.get("url")


def get_first_paragraph(text):
    """Return the first non-empty paragraph as a one-item list, or an empty list."""
    paragraphs = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
    return paragraphs[:1]


def is_about_country(article, pattern):
    """True when the summary or opening paragraph matches the given pattern."""
    if pattern is None:
        return True
    summary = article.get("summary") or ""
    first_paragraph = " ".join(get_first_paragraph(article.get("text")))
    return bool(pattern.search(f"{summary} {first_paragraph}"))


def extract_first_paragraph(html_text):
    """Extract and clean the first <p> tag from an HTML string."""
    match = _FIRST_P_RE.search(html_text or "")
    return _clean_html(match.group(1)) if match else ""


def fetch_xml_from_url(url, timeout=10, session=None):
    """Fetch and parse an XML/RSS feed, returning None on network or parse errors."""
    client = session or requests
    try:
        resp = client.get(url, headers=REQUEST_HEADERS_BOT, timeout=timeout)
        resp.raise_for_status()
        return ET.fromstring(resp.content)
    except (requests.RequestException, ET.ParseError) as exc:
        print(f"Warning: failed to fetch/parse RSS feed {url}: {exc}")
        return None


# --- Internal RSS helpers ---

def _clean_html(text):
    """Strip HTML tags, unescape entities, and remove zero-width characters."""
    cleaned = html.unescape(_TAG_RE.sub("", text or ""))
    return _ZERO_WIDTH_RE.sub("", cleaned).strip()


def _clean_link(item):
    """Return the item's link stripped of query parameters and whitespace."""
    return (item.findtext("link") or "").split("?")[0].strip()


def _parse_rss_date(item):
    """Parse an RSS item's pubDate into a timezone-aware datetime, or None."""
    pub_str = item.findtext("pubDate") or ""
    if not pub_str:
        return None
    try:
        dt = parsedate_to_datetime(pub_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _build_article(
    *,
    article_id,
    web_url,
    pub_date,
    title,
    abstract,
    source_name,
    section_name=None,
    byline=None,
    image_url=None,
    image_credit=None,
):
    """Build a normalized article dictionary."""
    multimedia = None
    if image_url:
        multimedia = {"default": {"url": image_url}}
        if image_credit:
            multimedia["credit"] = image_credit

    article = {
        "_id": article_id,
        "web_url": web_url,
        "pub_date": pub_date,
        "headline": {"main": title},
        "abstract": abstract,
        "section_name": section_name or source_name,
        "source_name": source_name,
        "multimedia": multimedia,
    }
    if byline is not None:
        article["byline"] = {"original": byline} if byline else {}
    return article


# --- Newspaper fetchers ---

def fetch_ft(country, days_ago=3):
    """Fetch recent country articles from the Financial Times RSS feed."""
    root = fetch_xml_from_url(f"https://www.ft.com/{country.lower()}?format=rss")
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    articles = []

    for item in root.findall(".//item"):
        pub_dt = _parse_rss_date(item)
        if pub_dt and pub_dt < cutoff:
            continue

        link = item.findtext("link", "")
        articles.append(
            _build_article(
                article_id=item.findtext("guid") or link,
                web_url=link,
                pub_date=pub_dt.isoformat() if pub_dt else "",
                title=item.findtext("title", "No title"),
                abstract=item.findtext("description", ""),
                source_name="Financial Times",
                byline="",
            )
        )
    return articles


def fetch_politico(country, days_ago=3):
    """Fetch recent country articles from POLITICO Europe's country RSS feed."""
    root = fetch_xml_from_url(f"https://www.politico.eu/country/{country.lower()}/feed/")
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    articles = []

    for item in root.findall(".//item"):
        link = _clean_link(item)
        if "/article/" not in link:
            continue

        pub_dt = _parse_rss_date(item)
        if not pub_dt or pub_dt < cutoff:
            continue

        title = html.unescape((item.findtext("title") or "").strip())
        summary = _clean_html(item.findtext("description"))
        first_para = extract_first_paragraph(
            item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded")
        )

        # Avoid duplicating if summary and first paragraph are identical
        if first_para and first_para != summary:
            abstract = f"{summary}\n\n{first_para}" if summary else first_para
        else:
            abstract = summary

        articles.append(
            _build_article(
                article_id=link,
                web_url=link,
                pub_date=pub_dt.isoformat(),
                title=title,
                abstract=abstract,
                source_name="POLITICO",
            )
        )
    return articles


def fetch_economist(days_ago=3, country_pattern=None):
    """Fetch recent country articles from The Economist's latest RSS feed."""
    root = fetch_xml_from_url("https://www.economist.com/latest/rss.xml")
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    articles = []

    for item in root.findall(".//item"):
        pub_dt = _parse_rss_date(item)
        if not pub_dt or pub_dt < cutoff:
            continue

        title = html.unescape((item.findtext("title") or "").strip())
        summary = _clean_html(item.findtext("description"))
        if country_pattern and not country_pattern.search(f"{title} {summary}"):
            continue

        link = _clean_link(item)
        articles.append(
            _build_article(
                article_id=link,
                web_url=link,
                pub_date=pub_dt.isoformat(),
                title=title,
                abstract=summary,
                source_name="The Economist",
            )
        )
    return articles


def fetch_france24(country, days_ago=3):
    """Fetch recent country articles from France 24's English tag RSS feed."""
    root = fetch_xml_from_url(f"https://www.france24.com/en/tag/{country.lower()}/rss")
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    articles = []

    for item in root.findall(".//item"):
        link = _clean_link(item)
        if "/en/video/" in link:
            continue

        pub_dt = _parse_rss_date(item)
        if not pub_dt or pub_dt < cutoff:
            continue

        title = html.unescape((item.findtext("title") or "").strip())
        summary = _clean_html(item.findtext("description"))
        section = (item.findtext("category") or "France 24").strip()
        enclosure = item.find("enclosure")

        articles.append(
            _build_article(
                article_id=link,
                web_url=link,
                pub_date=pub_dt.isoformat(),
                title=title,
                abstract=summary,
                source_name="France 24",
                section_name=section,
                image_url=enclosure.get("url") if enclosure is not None else None,
                image_credit=(item.findtext("source") or "").strip(),
            )
        )
    return articles


def fetch_bbc(days_ago=3, country_pattern=None):
    """Fetch recent country articles from BBC News regional RSS feeds."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    seen_links = set()
    articles = []
    bbc_feeds = [
        "http://feeds.bbci.co.uk/news/world/europe/rss.xml",
        "http://feeds.bbci.co.uk/news/world/middle_east/rss.xml",
        "http://feeds.bbci.co.uk/news/world/rss.xml",
    ]

    with requests.Session() as session:
        for feed_url in bbc_feeds:
            root = fetch_xml_from_url(feed_url, session=session)
            if root is None:
                continue

            for item in root.findall(".//item"):
                link = _clean_link(item)
                if not link or link in seen_links:
                    continue

                pub_dt = _parse_rss_date(item)
                if not pub_dt or pub_dt < cutoff:
                    continue

                title = html.unescape((item.findtext("title") or "").strip())
                summary = _clean_html(item.findtext("description"))
                if country_pattern and not country_pattern.search(f"{title} {summary}"):
                    continue

                thumb = item.find("{http://search.yahoo.com/mrss/}thumbnail")
                seen_links.add(link)
                articles.append(
                    _build_article(
                        article_id=link,
                        web_url=link,
                        pub_date=pub_dt.isoformat(),
                        title=title,
                        abstract=summary,
                        source_name="BBC News",
                        image_url=thumb.get("url") if thumb is not None else None,
                    )
                )
    return articles


def fetch_guardian(country, days_ago=3):
    """Fetch recent country articles from The Guardian RSS feed."""
    feed_url = f"https://www.theguardian.com/world/{country.lower()}/rss"
    root = fetch_xml_from_url(feed_url)
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    articles = []

    for item in root.findall(".//item"):
        link = _clean_link(item)
        title = html.unescape((item.findtext("title") or "").strip())

        # Skip letters, podcasts, and liveblogs
        if not link or title.endswith("| Letters") or "/audio/" in link or "/live/" in link:
            continue

        pub_dt = _parse_rss_date(item)
        if not pub_dt or pub_dt < cutoff:
            continue

        # Grab only the first <p> tag (standfirst)
        summary = extract_first_paragraph(html.unescape(item.findtext("description") or ""))

        creator = html.unescape(
            (item.findtext("{http://purl.org/dc/elements/1.1/}creator") or "").strip()
        )
        byline = f"By {creator}" if creator and not creator.lower().startswith("by ") else creator

        # Highest-width image + photo credit
        image_url, image_credit = None, None
        media_items = item.findall("{http://search.yahoo.com/mrss/}content")
        if media_items:
            best = max(media_items, key=lambda m: int(m.get("width") or 0))
            image_url = best.get("url")
            credit_el = best.find("{http://search.yahoo.com/mrss/}credit")
            if credit_el is not None and credit_el.text:
                image_credit = html.unescape(credit_el.text.strip())

        articles.append(
            _build_article(
                article_id=link,
                web_url=link,
                pub_date=pub_dt.isoformat(),
                title=title,
                abstract=summary,
                source_name="The Guardian",
                byline=byline,
                image_url=image_url,
                image_credit=image_credit,
            )
        )
    return articles


def fetch_nyt(days_ago=3, country_pattern=None):
    """Fetch recent country articles from NYT section RSS feeds."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_ago)
    seen_links = set()
    articles = []
    nyt_feeds = [
        "https://rss.nytimes.com/services/xml/rss/nyt/Europe.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/MiddleEast.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    ]

    with requests.Session() as session:
        for feed_url in nyt_feeds:
            root = fetch_xml_from_url(feed_url, session=session)
            if root is None:
                continue

            for item in root.findall(".//item"):
                link = _clean_link(item)
                if not link or link in seen_links:
                    continue

                pub_dt = _parse_rss_date(item)
                if not pub_dt or pub_dt < cutoff:
                    continue

                title = html.unescape((item.findtext("title") or "").strip())
                summary = _clean_html(item.findtext("description"))
                categories = " ".join((c.text or "") for c in item.findall("category"))

                if country_pattern and not country_pattern.search(f"{title} {summary} {categories}"):
                    continue

                media = item.find("{http://search.yahoo.com/mrss/}content")
                seen_links.add(link)
                articles.append(
                    _build_article(
                        article_id=link,
                        web_url=link,
                        pub_date=pub_dt.isoformat(),
                        title=title,
                        abstract=summary,
                        source_name="The New York Times",
                        image_url=media.get("url") if media is not None else None,
                    )
                )
    return articles
