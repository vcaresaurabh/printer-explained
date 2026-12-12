#!/usr/bin/env python3
"""Compliance and quality checks for the built site in public/.

    python3 tools/check.py             # normal run
    python3 tools/check.py --release   # also fails while publisher details are missing

Run it after every build. It needs only Python (and uses `php -l` if PHP is
installed). It reads the finished files exactly as a visitor's browser or an
ad reviewer would receive them, and fails on anything that breaks the rules
this site is built on:

  * written guides only: no phone numbers, no call/chat/remote offers, no
    prices, no ratings or testimonials, no urgency, no hosted downloads
  * identity and independence shown on every page
  * one readable script, no inline code, no pop-ups, redirects or cloaking
  * nothing loaded from other websites unless the visitor allows Google tags
  * every link, anchor, image and guide section really exists
"""

import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_config as C  # noqa: E402
from guides_data import GUIDES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public"
RELEASE = "--release" in sys.argv

PENDING = not (C.PUBLISHER_NAME.strip() and C.PUBLISHER_ADDRESS.strip())
ALLOWED_PLACEHOLDERS = {"[PUBLISHER LEGAL NAME]", "[PUBLISHER ADDRESS]"} if PENDING else set()
INDEPENDENCE = ("Print Assist Guide is an independent publisher of written guides. It is not affiliated with, "
                "approved by or paid by any printer manufacturer.")

# Wording that must never appear in visible text, even in a "we do not..." sentence.
BANNED = [
    r"\btech(nical)? support\b", r"\bsupport (service|team|agent|plan|line|number|package|desk)s?\b",
    r"\bcustomer (support|service|care)\b", r"\bhelp ?desk\b", r"\bhelp ?line\b", r"\bhot ?line\b",
    r"\brepair (service|shop|center|centre)s?\b", r"\btechnicians?\b", r"\bour (experts?|specialists?|engineers?|agents?)\b",
    r"\bcertified\b", r"\bauthori[sz]ed\b", r"\bofficial partner\b",
    r"\bcall (us|now|today|our|me|toll)\b", r"\b(give us|make) a call\b", r"\btoll[- ]free\b", r"\b24\s?/\s?7\b",
    r"\b(talk|speak|chat) (to|with) (an?|our|the) \w+", r"\blive agent\b", r"\bchat (now|with us)\b",
    r"\b(get|need) help now\b", r"\binstant(ly)? fix", r"\bfix it now\b", r"\bwe('ll| will| can)? (fix|repair|solve)\b",
    r"\bguarantee[ds]?\b", r"\bmoney[- ]back\b", r"\bdiscount", r"\d\s?% off\b", r"\blimited[- ]time\b", r"\bact now\b",
    r"\bhurry\b", r"\bcountdown\b", r"\b(offer|deal) (ends|expires)\b", r"\bbuy now\b", r"\border now\b",
    r"\badd to cart\b", r"\bcheckout\b", r"\bsubscri(be|ption)", r"\bfree trial\b", r"\bpricing\b", r"\bper month\b",
    r"\bdownload (now|here)\b", r"\bremote (session|support|assistance)\b", r"\btestimonials?\b",
    r"\bcustomer reviews?\b", r"\brated\b", r"\b\d(\.\d)? (out of 5|stars?)\b", r"\btrusted by\b", r"\baward", r"#1\b",
    r"\bbest[- ]in[- ]class\b", r"\bsponsored\b(?! by or paid)",
]
BANNED_RE = [re.compile(p, re.I) for p in BANNED]
PHONE_RE = re.compile(r"(?<![\w.])\+?\d[\d\s().\-]{7,}\d(?![\w])")
PRICE_RE = re.compile(r"[$€£₹]\s?\d|\b\d+(\.\d\d)?\s?(USD|dollars|rupees)\b", re.I)
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z0-9 '\-]{3,}\]")
BAD_SCHEMES = ("tel:", "sms:", "mailto:", "callto:", "skype:", "whatsapp:", "facetime:", "javascript:", "data:", "intent:")
BAD_FILE_EXT = re.compile(r"\.(exe|msi|dmg|pkg|zip|rar|7z|apk|bat|cmd|scr|iso|deb|rpm|jar|ps1|vbs)(\?|#|$)", re.I)
FORBIDDEN_TAGS = {"style", "iframe", "frame", "object", "embed", "applet", "audio", "video", "base", "marquee", "dialog", "noscript"}
OK_FILE_TYPES = {".html", ".css", ".js", ".php", ".jpg", ".png", ".svg", ".ico", ".woff2", ".txt", ".xml", ".htaccess"}

failures = []
warnings = []
passed = []


def fail(group, msg):
    failures.append("%s: %s" % (group, msg))


class Page(HTMLParser):
    """Collects what the checks need from one HTML file."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []          # (tag, attrs dict)
        self.ids = set()
        self.text = []          # visible text pieces
        self.footer_text = []
        self.stack = []
        self.script_inline = ""
        self.title = ""
        self.h1 = []
        self._in = {"script": 0, "footer": 0, "title": 0, "h1": 0}
        self.by_class = {}      # text inside elements carrying a class we care about
        self._open = []         # open (non-void) tags, each with the watched classes it carries

    WATCHED = ("g-meta", "about-guide", "stop-box", "trio")
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag not in self.VOID:
            self._open.append((tag, [c for c in (a.get("class") or "").split() if c in self.WATCHED]))
        if "id" in a:
            if a["id"] in self.ids:
                fail("html", "duplicate id #%s" % a["id"])
            self.ids.add(a["id"])
        if tag in self._in:
            self._in[tag] += 1
            if tag == "h1":
                self.h1.append("")

    def handle_endtag(self, tag):
        if tag in self._in and self._in[tag]:
            self._in[tag] -= 1
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i][0] == tag:
                del self._open[i:]
                break

    def handle_data(self, data):
        if self._in["script"]:
            self.script_inline += data
            return
        if self._in["title"]:
            self.title += data
            return
        self.text.append(data)
        for _, classes in self._open:
            for c in classes:
                self.by_class[c] = self.by_class.get(c, "") + data
        if self._in["footer"]:
            self.footer_text.append(data)
        if self._in["h1"]:
            self.h1[-1] += data

    def all(self, tag, **want):
        out = []
        for t, a in self.tags:
            if t != tag:
                continue
            ok = True
            for k, v in want.items():
                k = k.rstrip("_")
                if v is True:
                    ok = ok and k in a
                elif k == "class":
                    ok = ok and v in (a.get("class") or "").split()
                else:
                    ok = ok and a.get(k) == v
            if ok:
                out.append(a)
        return out


def load_pages():
    pages = {}
    for f in sorted(OUT.rglob("*.html")):
        rel = "/" + f.relative_to(OUT).as_posix()
        url = rel[:-len("index.html")] if rel.endswith("/index.html") else rel
        p = Page()
        p.feed(f.read_text(encoding="utf-8"))
        p.raw = f.read_text(encoding="utf-8")
        pages[url] = p
    return pages


def resolve(path):
    """The file in public/ that a site-relative URL path points at, or None."""
    path = path.split("?")[0]
    target = OUT / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    return target if target.is_file() else None


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def check_page(url, p, pages):
    g = "page %s" % url
    text = norm(" ".join(p.text))
    plain = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')

    # ---- structure and metadata
    html_tags = p.all("html")
    if not html_tags or html_tags[0].get("lang") != "en":
        fail(g, 'missing <html lang="en">')
    if len(p.h1) != 1 or not norm(p.h1[0]):
        fail(g, "must have exactly one <h1> (found %d)" % len(p.h1))
    if not 10 <= len(norm(p.title)) <= 70:
        fail(g, "title should be 10-70 characters (is %d)" % len(norm(p.title)))
    metas = {a.get("name") or a.get("property"): a.get("content", "") for a in p.all("meta")}
    if not 50 <= len(metas.get("description", "")) <= 160:
        fail(g, "meta description must be 50-160 characters")
    if "width=device-width" not in metas.get("viewport", ""):
        fail(g, "missing viewport meta")
    for prop in ("og:title", "og:description", "og:url", "og:image", "og:type", "og:site_name"):
        if not metas.get(prop):
            fail(g, "missing %s" % prop)
    canon = [a.get("href") for a in p.all("link", rel="canonical")]
    if url != "/404.html" and canon != [C.SITE_URL + url]:
        fail(g, "canonical must be %s (found %s)" % (C.SITE_URL + url, canon))
    robots = metas.get("robots", "")
    noindex_expected = PENDING or url in ("/404.html", "/contact/thanks/", "/contact/not-sent/")
    if ("noindex" in robots) != noindex_expected:
        fail(g, "robots meta is %r but noindex expected=%s" % (robots, noindex_expected))
    if any(a.get("http-equiv", "").lower() == "refresh" for a in p.all("meta")):
        fail(g, "meta refresh (redirect) is not allowed")
    if "main" not in p.ids or not p.all("a", class_="skip"):
        fail(g, "missing skip link or <main id=main>")

    # ---- no inline code, exactly one script
    scripts = p.all("script")
    if len(scripts) != 1:
        fail(g, "must contain exactly one <script> (found %d)" % len(scripts))
    for s in scripts:
        src = s.get("src", "")
        if not src.startswith("/assets/js/site.js") or "defer" not in s:
            fail(g, "the only script must be /assets/js/site.js with defer (found %r)" % src)
    if p.script_inline.strip():
        fail(g, "inline script found")
    for tag, a in p.tags:
        if tag in FORBIDDEN_TAGS:
            fail(g, "<%s> is not allowed" % tag)
        for k in a:
            if k == "style":
                fail(g, "inline style attribute on <%s>" % tag)
            if k.startswith("on"):
                fail(g, "inline event handler %s on <%s>" % (k, tag))
        if tag == "a" and a.get("target"):
            fail(g, "links must not open new windows (target=%s)" % a.get("target"))
        if "download" in a:
            fail(g, "download attribute is not allowed (no hosted downloads)")

    # ---- every resource comes from this site and exists
    resources = []
    for a in p.all("img"):
        resources.append(a.get("src", ""))
        resources += [part.strip().split(" ")[0] for part in (a.get("srcset") or "").split(",") if part.strip()]
        if "alt" not in a:
            fail(g, "image without alt: %s" % a.get("src"))
        if not (a.get("width") and a.get("height")):
            fail(g, "image without width/height: %s" % a.get("src"))
        if a.get("loading") != "lazy" and a.get("loading") != "eager" and a.get("fetchpriority") != "high":
            fail(g, "image must be lazy-loaded or marked eager: %s" % a.get("src"))
    for a in p.all("link"):
        if a.get("rel") != "canonical":
            resources.append(a.get("href", ""))
    resources += [a.get("src", "") for a in p.all("script")] + [a.get("src", "") for a in p.all("source")]
    for r in resources:
        if not r.startswith("/") or r.startswith("//"):
            fail(g, "resource is not served from this site: %r" % r)
        elif not resolve(r):
            fail(g, "missing file: %s" % r)

    # ---- links
    for a in p.all("a"):
        href = a.get("href")
        if href is None:
            fail(g, "<a> without href")
            continue
        low = href.lower()
        if low.startswith(BAD_SCHEMES):
            fail(g, "link type not allowed: %s" % href)
        elif BAD_FILE_EXT.search(low):
            fail(g, "link to a downloadable file is not allowed: %s" % href)
        elif href.startswith("#"):
            if href[1:] not in p.ids:
                fail(g, "anchor %s does not exist on the page" % href)
        elif href.startswith("/") and not href.startswith("//"):
            path, _, frag = href.partition("#")
            if not resolve(path):
                fail(g, "broken internal link: %s" % href)
            elif frag and frag not in pages.get(path, Page()).ids:
                fail(g, "anchor #%s does not exist on %s" % (frag, path))
            if not (path.endswith("/") or path.endswith(".html")):
                fail(g, "internal link should end with a slash: %s" % href)
        else:
            u = urlparse(href)
            if u.scheme != "https" or u.hostname not in C.ALLOWED_EXTERNAL_HOSTS:
                fail(g, "outside link is not on the allowed list: %s" % href)
            if a.get("rel") != "noopener":
                fail(g, 'outside link needs rel="noopener": %s' % href)
            if u.query:
                fail(g, "outside link must not carry a query string: %s" % href)

    # ---- forms
    for a in p.all("form"):
        if url != "/contact/" or a.get("action") != "/contact.php" or (a.get("method") or "").lower() != "post":
            fail(g, "unexpected form (only the contact form posting to /contact.php is allowed)")

    # ---- wording
    for rx in BANNED_RE:
        m = rx.search(plain)
        if m:
            fail(g, "banned wording %r in: ...%s..." % (m.group(0), plain[max(0, m.start() - 50):m.end() + 40]))
    # The publisher's own postal address (which may hold a long postcode) is not a phone number.
    scan = plain.replace(C.PUBLISHER_ADDRESS.strip(), " ") if C.PUBLISHER_ADDRESS.strip() else plain
    for m in PHONE_RE.finditer(scan):
        if sum(ch.isdigit() for ch in m.group(0)) >= 10:
            fail(g, "looks like a phone number: %r" % m.group(0))
    m = PRICE_RE.search(plain)
    if m:
        fail(g, "looks like a price: %r" % m.group(0))
    for ph in set(PLACEHOLDER_RE.findall(text)) | set(re.findall(r"\{\{[^}]*\}\}|TODO|TBD|Lorem ipsum", text)):
        if ph not in ALLOWED_PLACEHOLDERS:
            fail(g, "leftover placeholder %s" % ph)

    # ---- identity and independence on every page
    foot = norm(" ".join(p.footer_text))
    if INDEPENDENCE not in foot:
        fail(g, "footer is missing the independence statement")
    if "Telephone: None" not in foot or C.CONTACT_EMAIL not in foot:
        fail(g, "footer is missing the publisher block (email and Telephone: None)")
    pub = C.PUBLISHER_NAME.strip() or "[PUBLISHER LEGAL NAME]"
    addr = C.PUBLISHER_ADDRESS.strip() or "[PUBLISHER ADDRESS]"
    foot_plain = foot.replace("’", "'")
    if pub not in foot_plain or addr not in foot_plain:
        fail(g, "footer is missing the publisher name or address")
    hrefs = {a.get("href") for a in p.all("a")}
    for need in ("/privacy-policy/", "/terms-of-service/", "/disclaimer/", "/about/", "/contact/", "/privacy-policy/#choices"):
        if need not in hrefs:
            fail(g, "missing link to %s" % need)


def check_guides(pages):
    g = "guides"
    index = pages.get("/guides/")
    cards = [a.get("href") for a in index.all("a", class_="gcard")] if index else []
    if sorted(cards) != sorted("/%s/" % x["slug"] for x in GUIDES) or len(cards) != 20:
        fail(g, "the guides index must link to each of the 20 guides exactly once")
    for x in GUIDES:
        url = "/%s/" % x["slug"]
        p = pages.get(url)
        if not p:
            fail(g, "guide page missing: %s" % url)
            continue
        for need in ("for-you", "before", "first", "steps", "not-worked", "stop", "faq", "related"):
            if need not in p.ids:
                fail(g, "%s is missing the #%s section" % (url, need))
        steps = len(p.all("li", class_="step"))
        faqs = len(p.all("details", class_="faq"))
        related = [a.get("href") for a in p.all("a", class_="rel-card")]
        if not 5 <= steps <= 6:
            fail(g, "%s must have 5-6 steps (has %d)" % (url, steps))
        if not 2 <= faqs <= 4:
            fail(g, "%s must have 2-4 FAQs (has %d)" % (url, faqs))
        if len(related) != 3 or url in related:
            fail(g, "%s must link to 3 other related guides" % url)
        text = norm(" ".join(p.text))
        for need in ("This guide is for you if", "Before you start", "Try this first", "If that did not work", "When to stop"):
            if need not in text:
                fail(g, "%s is missing %r" % (url, need))
        meta = norm(p.by_class.get("g-meta", ""))
        for need in ("Published by", "First published", "Last updated", "minutes to read"):
            if need not in meta:
                fail(g, "%s: the line under the title is missing %r" % (url, need))
        if "official websites page" not in norm(p.by_class.get("stop-box", "")):
            fail(g, "%s: the 'When to stop' box must point to the official websites page" % url)
        if "independent publisher" not in norm(p.by_class.get("about-guide", "")):
            fail(g, "%s: the 'About this guide' note is missing" % url)
        if len(p.all("time", datetime=True)) < 2:
            fail(g, "%s must show machine-readable published and updated dates" % url)
        if x["n"] and ("Guide %02d" % x["n"]) not in text:
            fail(g, "%s does not show its guide number" % url)
    home = pages.get("/")
    if home:
        if len(home.all("input", class_="flip-toggle")) != 6:
            fail(g, "home page must have 6 decoder cards")
        home_links = {a.get("href") for a in home.all("a")}
        for x in GUIDES:
            if "/%s/" % x["slug"] not in home_links:
                fail(g, "home page does not link to /%s/" % x["slug"])


def check_site_files(pages):
    g = "site files"
    for f in OUT.rglob("*"):
        if f.is_file():
            ext = f.suffix.lower() or f.name
            if ext not in OK_FILE_TYPES:
                fail(g, "unexpected file type in public/: %s" % f.relative_to(OUT))

    # one script file, readable, no risky APIs
    js_files = list((OUT / "assets" / "js").glob("*"))
    if [f.name for f in js_files] != ["site.js"]:
        fail(g, "assets/js must contain only site.js")
    js = (OUT / "assets" / "js" / "site.js").read_text(encoding="utf-8")
    m = re.search(r"var GTM_ID = '([^']*)';", js)
    if not m or (m.group(1) != C.GTM_ID) or (m.group(1) and not re.fullmatch(r"GTM-[A-Z0-9]{4,12}", m.group(1))):
        fail(g, "site.js GTM_ID does not match site_config.py")
    if "var OPT_OUT_KEY = '%s';" % C.OPT_OUT_STORAGE_KEY not in js:
        fail(g, "site.js opt-out key does not match site_config.py")
    for need in ("navigator.globalPrivacyControl", "if (!GTM_ID || gpc || optedOut())", "'consent', 'default'", "region: CONSENT_DENIED_REGIONS"):
        if need not in js:
            fail(g, "site.js is missing %r" % need)
    for region in C.CONSENT_DENIED_REGIONS:
        if "'%s'" % region not in js:
            fail(g, "site.js is missing consent region %s" % region)
    risky = [r"\beval\s*\(", r"new Function", r"document\.write", r"\batob\s*\(", r"fromCharCode", r"userAgent", r"\.vendor\b",
             r"window\.open", r"location\.(replace|assign|href\s*=)", r"history\.(pushState|replaceState|back|go)\b",
             r"onbeforeunload", r"\balert\s*\(", r"\bconfirm\s*\(", r"\bprompt\s*\(", r"document\.cookie", r"\bfetch\s*\(",
             r"XMLHttpRequest", r"sendBeacon", r"innerHTML", r"setInterval", r"\\x[0-9a-f]{2}", r"webdriver", r"\{\{"]
    for rx in risky:
        if re.search(rx, js):
            fail(g, "site.js uses something that is not allowed here: %s" % rx)
    if max(len(line) for line in js.splitlines()) > 220:
        fail(g, "site.js has very long lines; it must stay readable (not minified)")
    external_js = set(re.findall(r"https?://[^\s'\"]+", js))
    if external_js != {"https://www.googletagmanager.com/gtm.js?id="}:
        fail(g, "site.js may only reference Google Tag Manager, found: %s" % sorted(external_js))

    css = (OUT / "assets" / "css" / "site.css").read_text(encoding="utf-8")
    if "@import" in css or re.search(r"url\(\s*[\"']?(https?:)?//", css):
        fail(g, "site.css must not load anything from other websites")
    for u in re.findall(r"url\(\s*[\"']?([^)\"']+)", css):
        if not resolve(u):
            fail(g, "site.css points at a missing file: %s" % u)

    ht = (OUT / ".htaccess").read_text(encoding="utf-8")
    active = "\n".join(line for line in ht.splitlines() if not line.strip().startswith("#"))
    for bad in ("HTTP_USER_AGENT", "HTTP_REFERER", "REMOTE_ADDR", "GEOIP", "RewriteMap", "{{"):
        if bad.lower() in active.lower():
            fail(g, ".htaccess must not use %s (no cloaking or visitor-based rules)" % bad)
    csp = re.search(r'Content-Security-Policy "([^"]+)"', active)
    if not csp:
        fail(g, ".htaccess is missing the Content-Security-Policy header")
    else:
        directives = {d.strip().split(" ")[0]: d.strip() for d in csp.group(1).split(";") if d.strip()}
        script_src = directives.get("script-src", "")
        if "'unsafe-inline'" in script_src or "'unsafe-eval'" in script_src or "*" in script_src.replace("https://*.", ""):
            fail(g, "CSP script-src must not allow inline code, eval or wildcards")
        if "https://www.googletagmanager.com" not in script_src:
            fail(g, "CSP script-src must allow Google Tag Manager")
        for need in ("default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'"):
            if need not in csp.group(1):
                fail(g, "CSP is missing %s" % need)
    if active.count("R=301") != 2 or "https://%s%%{REQUEST_URI}" % C.DOMAIN not in active:
        fail(g, ".htaccess must contain exactly the two canonical-host redirects")

    php = (OUT / "contact.php").read_text(encoding="utf-8")
    for need in ("const MAX_PER_HOUR = %d;" % C.FORM_MAX_PER_HOUR, "const TO_ADDRESS   = '%s';" % C.CONTACT_EMAIL,
                 "$_POST['website']", "hash('sha256'", "const WINDOW_SECONDS = 3600;"):
        if need not in php:
            fail(g, "contact.php is missing %r" % need)
    for bad in ("eval(", "base64_decode", "shell_exec", "system(", "exec(", "passthru", "curl_", "file_get_contents('http", "{{"):
        if bad in php:
            fail(g, "contact.php must not use %s" % bad)
    if shutil.which("php"):
        r = subprocess.run(["php", "-l", str(OUT / "contact.php")], capture_output=True, text=True)
        if r.returncode != 0:
            fail(g, "contact.php has a syntax error: %s" % (r.stdout + r.stderr).strip())
    else:
        warnings.append("PHP is not installed here, so contact.php syntax was not checked.")

    # robots.txt and sitemap.xml
    robots = (OUT / "robots.txt").read_text(encoding="utf-8")
    if "Disallow" in robots or "Sitemap: %s/sitemap.xml" % C.SITE_URL not in robots or "User-agent: *" not in robots:
        fail(g, "robots.txt must allow everything for every crawler and name the sitemap")
    locs = re.findall(r"<loc>([^<]+)</loc>", (OUT / "sitemap.xml").read_text(encoding="utf-8"))
    expected = sorted(C.SITE_URL + u for u in pages if u not in ("/404.html", "/contact/thanks/", "/contact/not-sent/"))
    if sorted(locs) != expected:
        fail(g, "sitemap.xml does not list exactly the indexable pages")
    for need in ("favicon.ico", "favicon.svg", "apple-touch-icon.png", "404.html", "contact/thanks/index.html", "assets/img/og.jpg"):
        if not (OUT / need).is_file():
            fail(g, "missing %s" % need)


def check_privacy_matches_code(pages):
    g = "privacy policy"
    p = pages.get("/privacy-policy/")
    if not p:
        fail(g, "privacy policy page missing")
        return
    text = norm(" ".join(p.text))
    needs = [
        "Global Privacy Control", "local storage", "Google Tag Manager", "remarketing",
        "delete it within %d months" % C.MESSAGE_RETENTION_MONTHS, "%d messages an hour" % C.FORM_MAX_PER_HOUR,
        "European Economic Area, the United Kingdom or Switzerland", "consent mode", "third-party vendors",
        "hashed", "one hour", "Our own code sets no cookies",
    ]
    for need in needs:
        if need not in text:
            fail(g, "the policy no longer mentions %r, which the code relies on" % need)
    if "ad-status" not in p.ids or "ad-toggle" not in p.ids or "choices" not in p.ids:
        fail(g, "the opt-out switch (#choices, #ad-status, #ad-toggle) is missing")
    hrefs = {a.get("href") for a in p.all("a")}
    for need in (C.GOOGLE_PARTNER_SITES_URL, C.GOOGLE_ADS_SETTINGS_URL):
        if need not in hrefs:
            fail(g, "missing link to %s" % need)
    contact = norm(" ".join(pages["/contact/"].text)) if "/contact/" in pages else ""
    if "delete it within %d months" % C.MESSAGE_RETENTION_MONTHS not in contact:
        fail(g, "the contact page must state the same retention period")
    about = norm(" ".join(pages["/about/"].text)) if "/about/" in pages else ""
    for need in ("Who publishes this site", "How the site is paid for", "editorial standards", "What this site does not do", "Independence"):
        if need.lower() not in about.lower():
            fail("about page", "missing section %r" % need)


def main():
    if not OUT.is_dir():
        sys.exit("public/ does not exist. Run: python3 tools/build.py")
    pages = load_pages()
    for url, p in pages.items():
        check_page(url, p, pages)
    check_guides(pages)
    check_site_files(pages)
    check_privacy_matches_code(pages)

    n_links = sum(len(p.all("a")) for p in pages.values())
    n_imgs = sum(len(p.all("img")) for p in pages.values())
    print("Checked %d pages, %d links, %d images, 1 script, 1 stylesheet, .htaccess and contact.php." % (len(pages), n_links, n_imgs))
    for w in warnings:
        print("NOTE  " + w)
    if failures:
        print("\nFAILED: %d problem(s)\n" % len(failures))
        for f in failures:
            print("  - " + f)
    else:
        print("PASS  wording, identity, links, code and policy checks all passed.")

    if PENDING:
        print("\nNOT READY TO GO LIVE: PUBLISHER_NAME and PUBLISHER_ADDRESS are empty in tools/site_config.py.")
        print("Every page shows a placeholder, a preview bar and noindex until they are filled in and the site is rebuilt.")
        if RELEASE:
            failures.append("release: publisher details are missing")
    if not C.GTM_ID:
        print("Google Tag Manager is off (GTM_ID is empty). No Google code is loaded.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
