"""Hourly briefing of foreign press coverage for a configured country.

Fetches recent articles from enabled newspapers, translates new headlines and
summaries into the target language, and emails one HTML digest. Article ids
that were already emailed are stored in seen_articles.json so later runs skip them.

Secrets are read only from the environment in this module.

Required environment variables:
    SENDER_EMAIL_ADDRESS, GMAIL_APP_PASSWORD
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path

from fetchers import (
    fetch_bbc,
    fetch_economist,
    fetch_france24,
    fetch_ft,
    fetch_guardian,
    fetch_nyt,
    fetch_politico,
    get_article_id,
    parse_pub_date,
)
from mailer import (
    build_section_html,
    format_local_date,
    send_email,
    wrap_email_html,
)
from tr_util import (
    COUNTRY_NAME,
    COUNTRY_PATTERN,
    MONTHS,
    TRANSLATION_TARGET,
    TZ,
)
from translation_util import Translator

# Comment out any newspaper you want to exclude from the digest.
ENABLED_NEWSPAPERS = [
    "nyt",
    "guardian",
    "ft",
    "politico",
    "economist",
    "france24",
    "bbc",
]

# Flip to True to preview the digest without calling deep-translator.
SKIP_TRANSLATION = False
DAYS_AGO = 3
MIN_ARTICLE_COUNT_TO_EMAIL = 3
SEEN_ARTICLES_FILE = Path("seen_articles.json")

FETCHERS = {
    "ft": lambda: fetch_ft(country=COUNTRY_NAME, days_ago=DAYS_AGO),
    "politico": lambda: fetch_politico(country=COUNTRY_NAME, days_ago=DAYS_AGO),
    "economist": lambda: fetch_economist(days_ago=DAYS_AGO, country_pattern=COUNTRY_PATTERN),
    "france24": lambda: fetch_france24(country=COUNTRY_NAME, days_ago=DAYS_AGO),
    "bbc": lambda: fetch_bbc(days_ago=DAYS_AGO, country_pattern=COUNTRY_PATTERN),
    "guardian": lambda: fetch_guardian(country=COUNTRY_NAME, days_ago=DAYS_AGO),
    "nyt": lambda: fetch_nyt(days_ago=DAYS_AGO, country_pattern=COUNTRY_PATTERN),
}


def load_seen_ids():
    if SEEN_ARTICLES_FILE.exists():
        return set(json.loads(SEEN_ARTICLES_FILE.read_text(encoding="utf-8")))
    return set()


def save_seen_ids(seen_ids):
    SEEN_ARTICLES_FILE.write_text(
        json.dumps(sorted(seen_ids), indent=2),
        encoding="utf-8",
    )


def filter_new_articles(articles, seen_ids, new_ids_this_run):
    """Return unseen articles and record their ids for this run."""
    new_articles = []
    for article in articles:
        article_id = get_article_id(article)
        if article_id not in seen_ids and article_id not in new_ids_this_run:
            new_ids_this_run.add(article_id)
            new_articles.append(article)
    return new_articles


def build_subject(article_count, translator):
    """Build and translate the email subject line."""
    en_title = f"{COUNTRY_NAME} in the Foreign Press ({article_count} new)"
    translated_title = translator.translate(en_title)
    now_local = format_local_date(datetime.now(TZ), TZ, MONTHS)
    return f"🌐 {translated_title} · {now_local}"


def main():
    if not ENABLED_NEWSPAPERS:
        print("No newspapers enabled in ENABLED_NEWSPAPERS. Nothing to do.")
        return

    seen_ids = load_seen_ids()
    new_ids_this_run = set()
    all_new_articles = []

    for paper in ENABLED_NEWSPAPERS:
        fetcher = FETCHERS.get(paper)
        if fetcher is None:
            raise ValueError(f"Unsupported newspaper: {paper}")

        articles = fetcher()
        print(f"Found {len(articles)} articles in {paper}")
        all_new_articles.extend(
            filter_new_articles(articles, seen_ids, new_ids_this_run)
        )
        time.sleep(1)

    # Newest story first, across every source.
    all_new_articles.sort(key=parse_pub_date, reverse=True)
    total_new = len(all_new_articles)

    if total_new < MIN_ARTICLE_COUNT_TO_EMAIL:
        print(f"Only {total_new} new article(s) found (minimum to email is {MIN_ARTICLE_COUNT_TO_EMAIL}). Skipping email.")
        return

    gmail_address = os.environ["SENDER_EMAIL_ADDRESS"]
    gmail_password = os.environ["GMAIL_APP_PASSWORD"]
    translator = Translator(
        target=TRANSLATION_TARGET,
        email=gmail_address,
        skip=SKIP_TRANSLATION,
    )

    cards_html = build_section_html(
        all_new_articles,
        translator,
        tz=TZ,
        months=MONTHS,
    )
    html_body = wrap_email_html([cards_html])
    subject = build_subject(total_new, translator)
    send_email(html_body, subject, gmail_address, gmail_password)
    print(f"{total_new} articles sent to receivers with subject = {subject}")

    seen_ids.update(new_ids_this_run)
    save_seen_ids(seen_ids)


if __name__ == "__main__":
    main()