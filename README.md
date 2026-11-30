# 🌐 news-digest-mailer

An automated foreign press briefing tool that collects recent news articles about a configured country (default: **Turkiye**) from major international newspapers, translates headlines and summaries into your target language (default: **Turkish**), and sends a clean, mobile-friendly HTML email digest.

---

## 📸 Preview

|                                                                                      |                                                                                  |
| ------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------- |
| ![Desktop preview](screenshots/desktop_screenshot.jpg) **Desktop view** (light mode) | ![Mobile preview](screenshots/mobile_screenshot.jpg) **Mobile view** (dark mode) |

---

## ✨ Features

* Pulls articles directly from official RSS feeds.
* Translates headlines and summaries using the free [MyMemory API](https://mymemory.translated.net/) via `deep-translator`.
* **Email Delivery:** Defaults to Gmail SMTP (`465`/SSL), while supporting any SMTP provider (`587`/STARTTLS) and multiple recipients.
* Swap out the country, timezone, month names, and target language via a config module (`tr_util.py`).

---

## 📰 Integrated Newspapers

| Newspaper | Fetch Method |
| :--- | :--- |
| **The New York Times** | Regional & section RSS feeds |
| **The Guardian** | Country tag RSS feed |
| **Financial Times** | Country RSS feed |
| **POLITICO Europe** | Country RSS feed |
| **The Economist** | Latest RSS feed |
| **France 24** | English country tag RSS feed |
| **BBC News** | Regional RSS feeds |

All feeds are fetched using Python's `requests` and `xml.etree.ElementTree` with a polite custom `User-Agent` header (`news-digest-mailer/1.0`) and connection reuse (`requests.Session`) for multi-feed outlets.

---

## 📁 Project Structure

```text
news-digest-mailer/
├── .github/
│   └── workflows/
│       └── news_digest_mailer.yml        # GitHub Actions workflow
├── screenshots/                          # Screenshots of the sent emails
├── fetchers.py                           # RSS feed fetchers and article normalizers
├── mailer.py                             # Responsive HTML card builder and SMTP delivery
├── main.py                               # Entry point
├── tr_util.py                            # Country, regex pattern, timezone, and locale settings
├── translation_util.py                   # Translation wrapper
├── seen_articles.json                    # Auto-updated state file of already-sent article IDs
└── requirements.txt                      # Python dependencies
```




---

## 🚀 Setup

### Prerequisites

* **Python 3.9+** (required for standard library `zoneinfo`)

### Installation & Run

1. Clone the repository and install dependencies:
   ```bash
     git clone https://github.com/ozlemuysal-git/news-digest-mailer.git
     cd news-digest-mailer
     pip install -r requirements.txt
   ```
2. Set the required environment variables:
   ```bash
     export SENDER_EMAIL_ADDRESS="your-email@gmail.com"
     export GMAIL_APP_PASSWORD="your-16-char-app-password"
   ```
   > **Note for Gmail users:** Use a [Google App Password](https://myaccount.google.com/apppasswords) (requires 2-Step Verification), not your regular Google account password.
3. Run the digest:
   ```bash
     python main.py
   ```

---

## ⚙️ Configuration & Customization

### Digest Settings (`main.py`)

* `ENABLED_NEWSPAPERS`: Comment out any newspaper you want to exclude.
* `DAYS_AGO`: Lookback window for RSS items (default: `3`).
* `MIN_LIMIT`: Minimum number of new articles required before sending an email (default: `3`).
* `SKIP_TRANSLATION`: Set to `True` to preview or test the digest in English without using MyMemory translation quota.

### Adapting for Another Country or Language

Create a new locale module (e.g., `de_util.py`) defining the same constants as `tr_util.py`:

* `COUNTRY_NAME`, `COUNTRY_ADJECTIVE`, `COUNTRY_PATTERN`
* `TZ`, `MONTHS`, `TRANSLATION_TARGET`

Then update the import in `main.py` to point to your new module.

### Other Email Providers & Multiple Recipients (`mailer.py`)

`send_email()` in `mailer.py` supports:

* **Multiple recipients:** Pass a list (`["a@example.com", "b@example.com"]`) or a comma-separated string (`"a@example.com, b@example.com"`) to `recipients`.
* **Non-Gmail SMTP:** Pass `smtp_host` and `smtp_port` (port `465` uses `SMTP_SSL`; port `587` automatically uses `STARTTLS`

---

## ⏰ Automation with GitHub Actions & cron-job.org

The workflow file is located at:

```text
.github/workflows/news_digest_mailer.yml
```

### Required Repository Setup

1. Add `SENDER_EMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` under **Settings → Secrets and variables → Actions**.
2. Ensure the workflow has **Read and write permissions** (`contents: write`) so it can commit updated `seen_articles.json` entries back to the repository after each email is sent.

### `cron-job.org`

GitHub Actions' native `on: schedule` cron triggers can experience significant delays (or be dropped altogether) during peak load. To ensure reliable, on-time hourly/daily delivery, this project is triggered externally via **[cron-job.org](https://cron-job.org/)** using GitHub's `workflow_dispatch` API:

* **URL:** `https://api.github.com/repos/<your-username>/news-digest-mailer/actions/workflows/digest.yml/dispatches`
* **Method:** `POST`
* **Headers:**
  * `Accept: application/vnd.github+json`
  * `Authorization: Bearer <YOUR_GITHUB_PAT>` *(Fine-grained token with* `Actions: Read and write` *permission)*
* **Request Body:**
  ```json
  {"ref": "main"}
  ```

---

## 📄 License

This project is licensed under the **GNU General Public License v3.0 (GPLv3)** — see the [LICENSE](LICENSE) file for details.

---

## 💬 Feedback

Found a bug, or want to suggest an improvement?

* **Open an Issue:** Feel free to [open an issue](https://github.com/ozlemuysal-git/news-digest-mailer/issues) with your feedback or suggestion.
