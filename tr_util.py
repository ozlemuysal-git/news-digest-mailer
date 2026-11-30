"""Turkiye specific locale, country, and translation settings.

To adapt the digest for another country, create a similar module (e.g.
de_util.py) with the same variable names and update the import in main.py.
"""

import re
from zoneinfo import ZoneInfo

COUNTRY_NAME = "Turkey"
COUNTRY_ADJECTIVE = "Turkish"

# Case-sensitive word-boundary match
# Matches "Turkey's", "Turkeys", "Turkish", "Türkiye", and "Turkiye".
COUNTRY_PATTERN = re.compile(
    rf"\b({re.escape(COUNTRY_NAME)}s?|{re.escape(COUNTRY_ADJECTIVE)}|Türkiye|Turkiye)\b"
)

TZ = ZoneInfo("Europe/Istanbul")
MONTHS = (
    "",
    "Oca",
    "Şub",
    "Mar",
    "Nis",
    "May",
    "Haz",
    "Tem",
    "Ağu",
    "Eyl",
    "Eki",
    "Kas",
    "Ara",
)

TRANSLATION_TARGET = "tr-TR"
