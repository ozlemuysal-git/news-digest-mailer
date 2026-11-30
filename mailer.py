"""HTML digest rendering and SMTP email delivery."""

import html
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlparse


def h(value):
    """Escape untrusted text for HTML content and attributes."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def safe_http_url(url):
    """Return url when it is absolute http(s); otherwise return an empty string.

    Article text is third-party data. Rejecting other schemes keeps
    javascript: and similar URLs out of the email.
    """
    if not isinstance(url, str):
        return ""
    candidate = url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return candidate
    return ""


def format_local_date(dt, tz, months):
    """Format a datetime as '25 Nov, 14:30' in the given timezone."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_local = dt.astimezone(tz)
    return f"{dt_local.day} {months[dt_local.month]}, {dt_local.strftime('%H:%M')}"


def get_image_info(article):
    """Return (url, short_credit) for the first image."""
    media = article.get("multimedia")
    url, credit = None, ""

    if isinstance(media, dict):
        url = media.get("default", {}).get("url") or media.get("thumbnail", {}).get("url")
        credit = media.get("credit", "")
    elif isinstance(media, list) and media:
        url = media[0].get("url")
        credit = media[0].get("copyright", "")

    # Photo credits are often "Agency / Photographer" or "Agency — Photographer".
    if credit:
        credit = credit.split("/")[0].split("—")[0].strip()

    return url, credit


def _build_image_td(article, article_url):
    """Build the image cell HTML for an article card, or an empty string."""
    raw_img_url, img_credit = get_image_info(article)
    img_url = safe_http_url(raw_img_url)
    if not img_url:
        return ""

    credit_html = (
        f'<div style="font-size: 9px; color: #94887a; margin-top: 4px; line-height: 1.2;">{h(img_credit)}</div>'
        if img_credit
        else ""
    )
    return (
        f'<td class="card-img-td" style="width: 190px; vertical-align: top; padding-right: 16px;">'
        f'<a href="{h(article_url)}" target="_blank" style="display: block;">'
        f'<img class="card-img" src="{h(img_url)}" alt="" style="width: 190px; height: auto; border-radius: 8px; display: block;">'
        f"</a>"
        f"{credit_html}"
        f"</td>"
    )


def _build_card_html(article, translator, tz, months):
    """Build the HTML card for a single article."""
    raw_date = article.get("pub_date") or article.get("published_date")
    published = (
        format_local_date(
            datetime.fromisoformat(raw_date.replace("Z", "+00:00")),
            tz,
            months,
        )
        if raw_date
        else ""
    )

    headline = article.get("headline", {})
    title = translator.translate(headline.get("main", article.get("title", "No title")))

    byline_data = article.get("byline", {})
    byline = byline_data.get("original", "") if isinstance(byline_data, dict) else byline_data

    abstract = "<br><br>".join(
        h(translator.translate(paragraph))
        for paragraph in article.get("abstract", "").split("\n\n")
        if paragraph.strip()
    )

    meta_line = " &middot; ".join(h(part) for part in (published, byline) if part)
    article_url = safe_http_url(article.get("web_url") or article.get("url") or "")
    img_td = _build_image_td(article, article_url)

    return f"""
        <div class="news-card" style="background-color: #fcfaf5; border: 1px solid #e5dfd3; border-radius: 10px; padding: 16px; margin-bottom: 16px;">
            <table width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse: collapse;">
                <tr>
                    {img_td}
                    <td class="card-text-td" style="vertical-align: top;">
                        <div style="font-size: 14px; font-weight: 700; color: #9a4b26; text-transform: uppercase; letter-spacing: 0.6px; margin-bottom: 6px;">
                            {h(article.get("source_name", ""))}
                        </div>
                        <a href="{h(article_url)}" target="_blank" style="font-size: 18px; font-weight: bold; color: #2c241b; text-decoration: none; display: block; margin-bottom: 6px; line-height: 1.35;">
                            {h(title)}
                        </a>
                        <div style="font-size: 13px; color: #7a6f62; margin-bottom: 10px;">
                            {meta_line}
                        </div>
                        <div style="font-size: 16px; color: #3a322a; line-height: 1.55;">
                            {abstract}
                        </div>
                    </td>
                </tr>
            </table>
        </div>
        """


def build_section_html(articles, translator, tz, months):
    """Build one card per article, image beside the text."""
    cards = [_build_card_html(article, translator, tz, months) for article in articles]
    return f'<div style="margin-bottom: 28px;">{"".join(cards)}</div>'


def wrap_email_html(sections_html):
    """Wrap section blocks in one responsive soft-sepia email."""
    return f"""<!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
      @media only screen and (max-width: 600px) {{
        .email-container {{
          padding: 1px !important;
          border-radius: 0 !important;
          border: none !important;
        }}
        .news-card {{
          padding: 5px !important;
          margin-bottom: 12px !important;
        }}
        .card-img-td, .card-text-td {{
          display: block !important;
          width: 100% !important;
          padding-right: 0 !important;
          box-sizing: border-box !important;
        }}
        .card-img-td {{
          margin-bottom: 12px !important;
        }}
        .card-img {{
          width: 100% !important;
          height: auto !important;
        }}
      }}
    </style>
    </head>
    <body style="margin: 0; padding: 0;">
        <div class="email-container" style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 960px; background-color: #f7f3eb; color: #2c241b; padding: 20px; border-radius: 8px; border: 1px solid #e2dacb; box-sizing: border-box;">
            {''.join(sections_html)}
        </div>
    </body>
    </html>"""


def _normalize_recipients(recipients, default_address):
    """Normalize a single address, comma-separated string, or list into a list of emails."""
    if not recipients:
        return [default_address]
    if isinstance(recipients, str):
        parsed = [addr.strip() for addr in recipients.split(",") if addr.strip()]
    else:
        parsed = [addr.strip() for addr in recipients if addr and addr.strip()]
    return parsed or [default_address]


def send_email(
    html_content,
    subject,
    sender_address,
    sender_password,
    recipients=None,
    smtp_host="smtp.gmail.com",
    smtp_port=465,
):
    """Email the briefing via SMTP (SSL on port 465, STARTTLS otherwise).

    `recipients` can be a list of emails, a comma-separated string, or None
    (which defaults to sending to `sender_address`).
    """
    recipient_list = _normalize_recipients(recipients, sender_address)

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender_address
    message["To"] = ", ".join(recipient_list)
    message.set_content("View this briefing in an HTML-compatible email client.")
    message.add_alternative(html_content, subtype="html")

    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as smtp:
            smtp.login(sender_address, sender_password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(smtp_host, smtp_port) as smtp:
            smtp.starttls()
            smtp.login(sender_address, sender_password)
            smtp.send_message(message)