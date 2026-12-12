"""Site settings for printassistguide.com.

Everything a person may need to change lives in this one file.
After any change, run:  python3 tools/build.py  then  python3 tools/check.py
"""

# ---------------------------------------------------------------- identity
SITE_URL = "https://printassistguide.com"   # no trailing slash
DOMAIN = "printassistguide.com"
BRAND = "Print Assist Guide"
CONTACT_EMAIL = "contact@printassistguide.com"

# The legal publisher. These two lines MUST be filled in before the site goes
# live or any ad points at it. While either is empty the build prints a
# bracketed placeholder, adds "noindex" to every page and check.py reports
# "NOT READY TO GO LIVE".
PUBLISHER_NAME = "SHISHIR ALE"
PUBLISHER_ADDRESS = "A 99, Near Bal Bharti Public School, Chander Nagar, Ghaziabad, Uttar Pradesh 201011, India"

# ------------------------------------------------------------- advertising
# Google Tag Manager container ID, e.g. "GTM-ABC1234".
# Leave empty and the site loads no Google code at all.
GTM_ID = ""

# ------------------------------------------------------------------- dates
# ISO dates (YYYY-MM-DD). Shown on every guide and on the policy pages.
FIRST_PUBLISHED = "2026-12-11"
LAST_UPDATED = "2026-12-11"
POLICY_EFFECTIVE = "2026-12-11"
COPYRIGHT_YEAR = "2026"

# --------------------------------------------- facts the policies rely on
# The Privacy Policy text and the code are both generated from these values,
# so they cannot drift apart. Change them here, never in the output files.
MESSAGE_RETENTION_MONTHS = 12      # how long contact messages are kept
FORM_MAX_PER_HOUR = 5              # contact form limit per visitor per hour
OPT_OUT_STORAGE_KEY = "pag_ads_optout"   # the one item saved in the browser

# Countries where Google's tags start with storage "denied" (consent mode):
# the European Economic Area, the United Kingdom and Switzerland.
CONSENT_DENIED_REGIONS = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK",
    "SI", "ES", "SE", "IS", "LI", "NO", "GB", "CH",
]

# ---------------------------------------------------------- external links
# The only outside websites this site may link to. check.py fails the build
# if any page links anywhere else.
MAKER_SITES = [
    # (plain-text name, official address, address as shown)
    ("HP", "https://support.hp.com/us-en", "support.hp.com"),
    ("Canon", "https://www.usa.canon.com/support", "usa.canon.com"),
    ("Epson", "https://epson.com/Support/Printers/sh/s1", "epson.com"),
    ("Brother", "https://support.brother.com/", "support.brother.com"),
    ("Xerox", "https://www.support.xerox.com/", "support.xerox.com"),
    ("Lexmark", "https://support.lexmark.com/en_us.html", "support.lexmark.com"),
]
PLATFORM_SITES = [
    ("Microsoft", "Printing in Windows", "https://support.microsoft.com/", "support.microsoft.com"),
    ("Apple", "Printing from a Mac, iPhone or iPad", "https://support.apple.com/", "support.apple.com"),
    ("Google", "Printing from a Chromebook or Android", "https://support.google.com/", "support.google.com"),
]
FTC_SCAM_URL = "https://consumer.ftc.gov/articles/how-spot-avoid-and-report-tech-support-scams"
GOOGLE_PARTNER_SITES_URL = "https://policies.google.com/technologies/partner-sites"
GOOGLE_ADS_SETTINGS_URL = "https://adssettings.google.com/"
GOOGLE_MY_AD_CENTER_URL = "https://myadcenter.google.com/"

ALLOWED_EXTERNAL_HOSTS = sorted({
    "support.hp.com", "www.usa.canon.com", "epson.com", "support.brother.com",
    "www.support.xerox.com", "support.lexmark.com", "support.microsoft.com",
    "support.apple.com", "support.google.com", "consumer.ftc.gov",
    "policies.google.com", "adssettings.google.com", "myadcenter.google.com",
})
