#!/usr/bin/env python3
"""Build printassistguide.com into public/.

    python3 tools/build.py

Reads   tools/site_config.py   settings (publisher, GTM ID, dates)
        tools/guides_data.py   the 20 guides
        tools/legal_text.py    Disclaimer, Privacy Policy, Terms
        src/                   stylesheet, the one script, form handler,
                               server rules, fonts, photos, icons
Writes  public/                the finished site: upload its contents to
                               public_html on the web host.

Needs Python 3.8+ and Pillow (pip install pillow). Nothing else.
"""

import datetime
import hashlib
import html
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_config as C  # noqa: E402
import legal_text  # noqa: E402
from guides_data import GUIDES, BY_SLUG, CATEGORIES, DECODER, TICKER  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("Pillow is missing. Install it with:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "public"

# ------------------------------------------------------------------ settings
PUB_PLACEHOLDER = "[PUBLISHER LEGAL NAME]"
ADDR_PLACEHOLDER = "[PUBLISHER ADDRESS]"
PENDING = not (C.PUBLISHER_NAME.strip() and C.PUBLISHER_ADDRESS.strip())
PUB = C.PUBLISHER_NAME.strip() or PUB_PLACEHOLDER
ADDR = C.PUBLISHER_ADDRESS.strip() or ADDR_PLACEHOLDER
RESOURCES_PATH = "/official-websites/"

if C.GTM_ID and not re.fullmatch(r"GTM-[A-Z0-9]{4,12}", C.GTM_ID):
    sys.exit("GTM_ID in tools/site_config.py must be empty or look like GTM-ABC1234")
if not re.fullmatch(r"[a-z0-9_]{3,40}", C.OPT_OUT_STORAGE_KEY):
    sys.exit("OPT_OUT_STORAGE_KEY must be lower-case letters, digits or underscores")


def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


def time_tag(iso):
    return '<time datetime="%s">%s</time>' % (iso, nice_date(iso))


# ---------------------------------------------------------------- text tools
def smart(s):
    """Straight quotes to curly quotes."""
    s = re.sub(r'(^|[\s(\[—–-])"', lambda m: m.group(1) + "“", s)
    s = s.replace('"', "”")
    s = re.sub(r"(^|[\s(\[“])'", lambda m: m.group(1) + "‘", s)
    return s.replace("'", "’")


def T(s):
    """Plain text for element content."""
    return html.escape(smart(s), quote=False)


def A(s):
    """Plain text for an attribute value."""
    return html.escape(smart(s), quote=True)


_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")


def M(s):
    """Light markup: **bold** and [words](url). Everything else is escaped."""
    out = _BOLD.sub(r"<strong>\1</strong>", html.escape(smart(s), quote=False))

    def link(m):
        words, url = m.group(1), m.group(2)
        if url.startswith("/") or url.startswith("#"):
            return '<a href="%s">%s</a>' % (url, words)
        return '<a href="%s" rel="noopener">%s</a>' % (url, words)

    return _LINK.sub(link, out)


# -------------------------------------------------------------------- icons
_ICONS = {
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "out": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "turn": '<path d="M4 12a8 8 0 0 1 14-5.3M20 4v5h-5M20 12a8 8 0 0 1-14 5.3M4 20v-5h5"/>',
    "stop": '<path d="M8 3h8l5 5v8l-5 5H8l-5-5V8z"/><path d="M12 8v5M12 16.5v.5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5v.5"/>',
    "no": '<circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
}


def icon(name, size=18, width=2.4):
    return ('<svg class="icon" width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
            % (size, size, width, _ICONS[name]))


def logo(size=40, dark=False):
    """The mark: a page with a folded corner whose fold forms a speech-bubble tail."""
    page, fold, lines = ("#F1C6B5", "#F6F1E7", "#5A2D52") if dark else ("#5A2D52", "#F1C6B5", "#F6F1E7")
    return ('<svg width="%d" height="%d" viewBox="0 0 40 40" aria-hidden="true">'
            '<path d="M7 3h18l10 10v20H20l-8 6v-6H7z" fill="%s"/><path d="M25 3v10h10z" fill="%s"/>'
            '<path d="M12 17h15M12 23h10" stroke="%s" stroke-width="2.6" stroke-linecap="round"/></svg>'
            % (size, size, page, fold, lines))


# ------------------------------------------------------------------- photos
IMG_WIDTHS = [480, 800, 1200, 2000]
IMG = {}  # name -> [(width, height, file name), ...] smallest first


def build_images():
    out = OUT / "assets" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for src in sorted((SRC / "img").glob("*.jpg")):
        im = Image.open(src).convert("RGB")
        full_w, full_h = im.size
        widths = [w for w in IMG_WIDTHS if w < full_w and w <= full_w * 0.8] + [full_w]
        variants = []
        for w in widths:
            h = round(full_h * w / full_w)
            name = "%s-%d.jpg" % (src.stem, w)
            resized = im if w == full_w else im.resize((w, h), Image.LANCZOS)
            resized.save(out / name, "JPEG", quality=76, optimize=True, progressive=True)
            variants.append((w, h, name))
        IMG[src.stem] = variants


def img(name, alt, sizes, cls="", eager=False, priority=False):
    """An <img> with srcset, width/height and lazy loading (unless it is at the top of the page)."""
    variants = IMG[name]
    fallback = [v for v in variants if v[0] <= 1200][-1]
    srcset = ", ".join("/assets/img/%s %dw" % (f, w) for w, h, f in variants)
    load = 'fetchpriority="high"' if priority else ('loading="eager"' if eager else 'loading="lazy"')
    klass = ' class="%s"' % cls if cls else ""
    return ('<img%s src="/assets/img/%s" srcset="%s" sizes="%s" width="%d" height="%d" alt="%s" %s decoding="async">'
            % (klass, fallback[2], srcset, sizes, fallback[0], fallback[1], A(alt), load))


# ----------------------------------------------------------- shared furniture
NAV = [
    ("guides", "/guides/", "All guides"),
    ("resources", RESOURCES_PATH, "Official websites"),
    ("about", "/about/", "About"),
    ("contact", "/contact/", "Contact"),
]


def nav_links(active):
    out = []
    for key, href, label in NAV:
        cur = ' aria-current="page"' if key == active else ""
        out.append('<a href="%s"%s>%s</a>' % (href, cur, label))
    out.append('<a class="nav-cta" href="/#decoder">Decode a message</a>')
    return "".join(out)


def header(active):
    links = nav_links(active)
    return (
        '<header class="site-header"><div class="wrap">\n'
        '<a class="brand" href="/" aria-label="Print Assist Guide home">%s<span class="brand-name">Print Assist <em>Guide</em></span></a>\n'
        '<nav class="nav nav-desktop" aria-label="Main">%s</nav>\n'
        '<details class="menu"><summary>%s<span class="menu-word">Menu</span></summary><nav class="nav" aria-label="Main menu">%s</nav></details>\n'
        '</div></header>\n' % (logo(40), links, icon("menu", 18), links)
    )


INDEPENDENCE = ("Print Assist Guide is an independent publisher of written guides. It is not affiliated with, "
                "approved by or paid by any printer manufacturer.")


def publisher_block(tel="Telephone: None"):
    return ('<strong class="pub-name">%s</strong>%s<br>\nEmail: %s<br>\n%s'
            % (T(PUB), T(ADDR), C.CONTACT_EMAIL, tel))


def footer():
    def col(title, links):
        items = "".join('<li><a href="%s">%s</a></li>' % (h, T(t)) for h, t in links)
        return '<nav class="foot-nav" aria-label="%s"><h2>%s</h2><ul>%s</ul></nav>\n' % (title, title, items)

    return (
        '<footer class="site-footer on-dark"><div class="wrap">\n<div class="foot-top">\n'
        '<div class="foot-brand">\n'
        '<a class="brand" href="/" aria-label="Print Assist Guide home">%s<span class="brand-name">Print Assist <em>Guide</em></span></a>\n'
        '<p class="foot-tag">Written printer guides in plain English. Free to read, for any brand.</p>\n'
        '<p class="foot-pub"><strong>Published by %s</strong><br>\n%s<br>\nEmail: %s<br>\nTelephone: None</p>\n'
        '</div>\n' % (logo(38, dark=True), T(PUB), T(ADDR), C.CONTACT_EMAIL)
        + col("Guides", [("/guides/#setting-up", "Setting up"), ("/guides/#fixing-a-problem", "Fixing a problem"),
                         ("/guides/", "All 20 guides"), (RESOURCES_PATH, "Official websites")])
        + col("This site", [("/about/", "About the publisher"), ("/about/#paid-for", "How the site is paid for"),
                            ("/about/#standards", "Editorial standards"), ("/contact/", "Suggest a guide or report an error")])
        + col("Policies", [("/disclaimer/", "Disclaimer"), ("/privacy-policy/", "Privacy Policy"),
                           ("/privacy-policy/#choices", "Your privacy choices"), ("/terms-of-service/", "Terms of Service")])
        + '</div>\n<div class="foot-legal">\n'
        '<p><strong>Independence statement:</strong> %s Brand and product names are used only to say which printers a guide covers and belong to their owners.</p>\n'
        '<p>We never phone readers, never ask for payment and never ask to connect to your computer or printer. For drivers, warranty or repairs, use your printer maker’s own website.</p>\n'
        '<p>© %s %s. All rights reserved.</p>\n'
        '</div>\n</div></footer>\n' % (INDEPENDENCE, C.COPYRIGHT_YEAR, T(PUB))
    )


PAGES = []      # (path, indexable) for the sitemap
ASSET_V = ""    # short hash of the stylesheet and script, set in main()


def page(path, title, desc, body, active="none", kind="website", noindex=False):
    """Wrap a page body in the shared shell and write it to public/."""
    if not 50 <= len(desc) <= 160:
        sys.exit("Meta description for %s must be 50-160 characters (it is %d)." % (path, len(desc)))
    canonical = C.SITE_URL + path
    full_title = title if path == "/" else "%s | %s" % (title, C.BRAND)
    robots = '<meta name="robots" content="noindex, follow">\n' if (noindex or PENDING) else ""
    canon = "" if path == "/404.html" else '<link rel="canonical" href="%s">\n' % canonical
    preview = ('<p class="preview-bar">Preview build: the publisher’s legal name and address are not filled in yet. '
               'This site is not ready to go live.</p>\n') if PENDING else ""
    doc = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>%(title)s</title>\n<meta name="description" content="%(desc)s">\n%(canon)s%(robots)s'
        '<meta property="og:type" content="%(kind)s">\n<meta property="og:site_name" content="%(brand)s">\n'
        '<meta property="og:title" content="%(title)s">\n<meta property="og:description" content="%(desc)s">\n'
        '<meta property="og:url" content="%(canonical)s">\n<meta property="og:image" content="%(site)s/assets/img/og.jpg">\n'
        '<meta name="theme-color" content="#F6F1E7">\n'
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n<link rel="icon" href="/favicon.ico" sizes="48x48">\n'
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        '<link rel="preload" href="/assets/fonts/fraunces-roman.woff2" as="font" type="font/woff2" crossorigin>\n'
        '<link rel="preload" href="/assets/fonts/atkinson-400.woff2" as="font" type="font/woff2" crossorigin>\n'
        '<link rel="stylesheet" href="/assets/css/site.css?v=%(v)s">\n'
        '<script src="/assets/js/site.js?v=%(v)s" defer></script>\n</head>\n<body>\n'
        '<a class="skip" href="#main">Skip to content</a>\n%(preview)s%(header)s<main id="main">\n%(body)s</main>\n%(footer)s</body>\n</html>\n'
    ) % {
        "title": A(full_title), "desc": A(desc), "canon": canon, "robots": robots, "kind": kind, "brand": C.BRAND,
        "canonical": canonical, "site": C.SITE_URL, "v": ASSET_V, "preview": preview,
        "header": header(active), "body": body, "footer": footer(),
    }
    target = OUT / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    PAGES.append((path, not noindex))


def crumbs(*trail):
    parts = ['<a href="/">Home</a>']
    for label, href in trail:
        parts.append('<a href="%s">%s</a>' % (href, T(label)) if href else T(label))
    return '<nav class="crumbs" aria-label="Breadcrumb">%s</nav>' % " / ".join(parts)


def faq_item(q, a, opened=False):
    return '<details class="faq"%s><summary>%s</summary><p>%s</p></details>\n' % (" open" if opened else "", T(q), M(a))


def guide_no(g):
    return "%02d" % g["n"]


# --------------------------------------------------------------------- home
def home():
    setup = [g for g in GUIDES if g["cat"] == "setup"]
    fix = [g for g in GUIDES if g["cat"] == "fix"]

    ticker = "".join("<span>%s</span>" % T('"%s"' % t) for t in TICKER + TICKER)

    hero = (
        '<section class="hero on-dark" data-pointer-stage>\n'
        + img("hero", "", "100vw", "hero-img", priority=True) + "\n"
        '<div class="hero-shade" aria-hidden="true"></div>\n<div class="hero-glow" aria-hidden="true"></div>\n'
        '<div class="hero-inner"><div class="wrap hero-copy">\n'
        '<p class="pill glass rv">Free, independent printer guides · any brand</p>\n'
        '<h1 class="rv">Printer trouble, explained in <span class="hl">plain English</span>.</h1>\n'
        '<p class="hero-sub rv">Step-by-step guides that tell you why your printer is acting up and what to try next. '
        'No phone numbers, no fees, and nobody asking to take over your computer.</p>\n'
        '<div class="hero-actions rv"><a class="btn btn-blush" href="/guides/">Browse all 20 guides%s</a>'
        '<a class="btn btn-glass glass" href="#decoder">Decode your error message%s</a></div>\n'
        '</div></div>\n'
        # Decorative, editorial illustrations. Deliberately not styled as alerts or status messages.
        '<div class="floats" aria-hidden="true">\n'
        '<div class="float float-a"><div class="note bob"><span class="note-eyebrow">INSIDE EVERY GUIDE</span>'
        '<ol><li><span>1</span>Why it happens</li><li><span>2</span>What to try, in order</li><li><span>3</span>When to stop</li></ol></div></div>\n'
        '<div class="float float-b"><div class="tag-lg glass bob bob-b">%s20 guides · free to read</div></div>\n'
        '<div class="float float-c"><div class="mini glass bob bob-c"><div class="mini-body"></div>'
        '<div class="mini-slot"><div class="sheet"><i></i><i></i><i></i></div></div>For inkjet and laser printers</div></div>\n'
        '</div>\n'
        '<div class="ticker" aria-hidden="true"><span class="ticker-label">Messages we explain</span>'
        '<div class="ticker-view"><div class="ticker-track">%s</div></div></div>\n'
        '</section>\n' % (icon("arrow"), icon("down"), logo(22, dark=True), ticker)
    )

    cards = []
    for d in DECODER:
        g = BY_SLUG[d["slug"]]
        fid = "flip-" + d["id"]
        cards.append(
            '<li class="flip-item rv">\n'
            '<input class="flip-toggle" type="checkbox" id="%(fid)s" aria-label="Turn over the card: %(label_a)s">\n'
            '<div class="flip"><div class="fi">\n'
            '<div class="face front">%(img)s<div class="front-text"><h3 class="flip-label">%(label)s</h3>'
            '<label class="flip-btn" for="%(fid)s">%(turn)sDecode this message</label></div></div>\n'
            '<div class="face back on-dark"><p class="eyebrow">Usually means</p><p>%(means)s</p>'
            '<p class="eyebrow">Check this first</p><p>%(first)s</p>'
            '<div class="back-row"><a href="/%(slug)s/" aria-label="Open the guide: %(title_a)s">Open the guide%(arrow)s</a>'
            '<label class="turn-back" for="%(fid)s">Turn back</label></div></div>\n'
            '</div></div>\n</li>\n' % {
                "fid": fid, "label": T(d["label"]), "label_a": A(d["label"]), "means": T(d["means"]), "first": T(d["first"]),
                "slug": d["slug"], "title_a": A(g["title"]), "turn": icon("turn", 16), "arrow": icon("arrow", 15, 2.6),
                "img": img(d["img"], d["alt"], "(min-width: 1100px) 390px, (min-width: 700px) 50vw, 100vw"),
            })
    decoder = (
        '<section class="decoder" id="decoder"><div class="wrap">\n'
        '<div class="sec-head rv"><div><p class="eyebrow">Message decoder</p>'
        '<h2 class="h2">What is your printer telling you?</h2></div>'
        '<p>Hover over or tap the message you see. The card turns over to show what it usually means and what to check first.</p></div>\n'
        '<ul class="flip-grid">\n%s</ul>\n</div></section>\n' % "".join(cards)
    )

    def pan(cat, guides, photo, alt, extra):
        info = CATEGORIES[cat]
        links = "".join('<li><a href="/%s/">%s</a></li>' % (g["slug"], T(g["nav"])) for g in guides)
        return (
            '<div class="pan %s on-dark">%s<div class="pan-body"><p class="eyebrow">%d guides</p><h3>%s</h3><p>%s</p>'
            '<ul class="pan-list">%s</ul></div></div>\n'
            % (extra, img(photo, alt, "(min-width: 981px) 60vw, 100vw"), len(guides), info["name"], T(info["blurb"]), links)
        )

    ways = (
        '<section class="ways"><div class="wrap">\n'
        '<div class="ways-head rv"><h2 class="h2">Two ways in. Twenty guides.</h2>'
        '<a class="more-link" href="/guides/">See the full library</a></div>\n<div class="pans rv">\n'
        + pan("setup", setup, "setup", "A person sitting at a desk beside a white home printer", "pan-setup")
        + pan("fix", fix, "fix", "A person bending down to check a home printer on a small table", "pan-fix")
        + '</div>\n</div></section>\n'
    )

    how = (
        '<section class="how">%s<div class="wrap">\n'
        '<div class="how-head rv"><p class="eyebrow">How every guide works</p>'
        '<h2 class="h2">The cause first. Then the fix. Then a clear point to stop.</h2></div>\n'
        '<div class="prog-rail" aria-hidden="true"><div class="prog"></div></div>\n'
        '<ol class="papers">\n'
        '<li class="sheet-card tilt-a rv"><span class="num">01</span><strong>Why it happens</strong>'
        '<span>A short, honest explanation of the likely cause, before any steps.</span></li>\n'
        '<li class="sheet-card tilt-b rv"><span class="num">02</span><strong>What to try, in order</strong>'
        '<span>The quickest, safest check first, then five or six numbered steps.</span></li>\n'
        '<li class="sheet-card tilt-c rv"><span class="num">03</span><strong>When to stop</strong>'
        '<span>A plain signal to go to your printer maker’s own website instead.</span></li>\n'
        '</ol>\n</div></section>\n' % img("texture", "", "100vw", "how-bg")
    )

    caution = (
        '<section class="caution on-dark">%s<div class="wrap">\n'
        '<div class="caution-copy rv"><p class="eyebrow">A word of caution</p>'
        '<h2 class="h2">Be wary of paid “printer help” pop-ups and callers.</h2>'
        '<p>Some websites, pop-ups and unexpected callers offer to fix printers for a fee or ask to connect to your computer. '
        'Genuine warning messages never ask you to phone a number. If anyone asks for payment or remote access to sort out a printer, '
        'close the page or hang up, and go to your printer maker’s own website.</p>'
        '<p><a href="%s" rel="noopener">How to spot and avoid this kind of scam (US Federal Trade Commission)</a></p></div>\n'
        '<ul class="never">'
        '<li class="glass rv">%sWe never phone readers.</li>'
        '<li class="glass rv">%sWe never ask for payment.</li>'
        '<li class="glass rv">%sWe never ask to connect to your computer.</li></ul>\n'
        '</div></section>\n' % (img("cozy", "", "100vw", "caution-bg"), C.FTC_SCAM_URL,
                                icon("no", 24, 2.2), icon("no", 24, 2.2), icon("no", 24, 2.2))
    )

    who = (
        '<section class="who"><div class="wrap">\n<div class="who-left rv">\n'
        '<h2 class="h2">Who publishes this site</h2>\n'
        '<div class="who-intro">%s<p>Print Assist Guide is an independent publisher of written guides. It is not connected to, '
        'approved by or paid by any printer maker. The publisher pays for the writing and the hosting.</p></div>\n'
        '<p class="pub-box">%s</p>\n'
        '<p><a class="more-link" href="/about/">More about the publisher and our editorial standards</a></p>\n'
        '</div>\n<div class="who-right rv">\n<h2 class="sr-only">Common questions</h2>\n'
        % (img("card-nothing", "A person reading printed pages at a desk beside a printer", "150px"), publisher_block())
        + faq_item("Is this my printer maker's website?", "No. Print Assist Guide is an independent publisher. Brand names appear only so you can tell whether a guide fits your printer. For warranty, repairs or official drivers, use your maker's own website.", True)
        + faq_item("Can you help me by phone, chat or remote access?", "No. We publish written guides only. We do not offer help by phone, chat, email or remote access, and we never will.")
        + faq_item("How is the site paid for?", "The publisher pays for it. We advertise the site on Google so that people can find the guides. We sell nothing and take no money from manufacturers.")
        + faq_item("I found a mistake in a guide. What should I do?", "Please tell us on the [contact page](/contact/). Name the guide and the step. We check every report and correct the guide if needed.")
        + '</div>\n</div></section>\n'
    )

    page("/", "Print Assist Guide: printer guides in plain English",
         "Free, independent printer guides in plain English. Twenty step-by-step guides for setting up a printer and fixing common problems. No calls, no fees.",
         hero + decoder + ways + how + caution + who, active="home")


# ------------------------------------------------------------- guides index
def gcard(g):
    return (
        '<li class="rv"><a class="gcard" href="/%s/"><span class="gcard-n">Guide %s · %d min</span>'
        '<span class="gcard-t">%s</span><span class="gcard-s">%s</span>'
        '<span class="gcard-go">Read the guide%s</span></a></li>\n'
        % (g["slug"], guide_no(g), g["mins"], T(g["title"]), T(g["short"]), icon("arrow", 15, 2.6))
    )


def guides_index():
    def section(cat, sid):
        info = CATEGORIES[cat]
        cards = "".join(gcard(g) for g in GUIDES if g["cat"] == cat)
        return (
            '<section class="cat-sec" id="%s" aria-labelledby="h-%s"><div class="wrap">\n'
            '<div class="cat-head rv"><h2 id="h-%s">%s</h2><span>%s</span></div>\n'
            '<ul class="card-grid">\n%s</ul>\n</div></section>\n' % (sid, sid, sid, info["name"], T(info["sub"]), cards)
        )

    body = (
        '<section class="page-head"><div class="wrap rv">\n<div class="page-head-copy">%s'
        '<h1 class="h1">All 20 printer guides</h1>'
        '<p class="lede">Ten guides for setting things up and ten for fixing a problem. Each one explains the cause, '
        'gives the steps in order, and says when to stop and go to your printer maker.</p></div>\n'
        '<fieldset class="seg"><legend>Show guides for</legend>'
        '<input type="radio" name="cat" id="cat-all" checked><label for="cat-all">All guides</label>'
        '<input type="radio" name="cat" id="cat-setup"><label for="cat-setup">Setting up</label>'
        '<input type="radio" name="cat" id="cat-fix"><label for="cat-fix">Fixing a problem</label></fieldset>\n'
        '</div></section>\n' % crumbs(("All guides", None))
        + section("setup", "setting-up") + section("fix", "fixing-a-problem")
        + '<section class="cta-row"><div class="wrap rv">\n'
        '<a class="cta-card plum" href="/#decoder"><strong>Not sure which guide you need?</strong>'
        '<span>Use the message decoder. Pick the words your screen shows, and it points you to the right guide.</span></a>\n'
        '<a class="cta-card" href="%s"><strong>Need a driver or a repair?</strong>'
        '<span>Drivers, warranty and repairs come only from your printer maker. Our official websites page lists their addresses.</span></a>\n'
        '</div></section>\n' % RESOURCES_PATH
    )
    page("/guides/", "All 20 printer guides",
         "All 20 Print Assist Guide guides in one place: ten for setting up a printer and ten for fixing common printing problems.",
         body, active="guides")


# --------------------------------------------------------------- guide page
def step_html(i, step):
    if "b" in step:
        inner = "<p>%s</p>" % M(step["b"])
    else:
        inner = ('<p class="os os-win"><span class="os-name">Windows 11</span>%s</p>'
                 '<p class="os os-mac"><span class="os-name">Mac</span>%s</p>' % (M(step["win"]), M(step["mac"])))
    return ('<li class="step rv"><span class="step-num" aria-hidden="true">%d</span>'
            '<div class="step-body"><h3>%s</h3>%s</div></li>\n' % (i, T(step["t"]), inner))


NUMBER_WORDS = {5: "five", 6: "six"}


def guide_page(g):
    cat = CATEGORIES[g["cat"]]
    cat_anchor = "/guides/#setting-up" if g["cat"] == "setup" else "/guides/#fixing-a-problem"
    published = g.get("published", C.FIRST_PUBLISHED)
    updated = g.get("updated", C.LAST_UPDATED)
    steps = g["steps"]
    n = len(steps)
    half = (n + 1) // 2
    has_os = any("win" in s for s in steps)

    hero = (
        '<section class="g-hero"><div class="wrap">\n<div class="g-hero-grid">\n<div class="g-hero-copy rv">\n%s\n'
        '<p class="g-tag">Guide %s · %s</p>\n<h1>%s</h1>\n<p class="g-intro">%s</p>\n'
        '<p class="g-meta">Published by %s · First published %s · Last updated %s · About %d minutes to read</p>\n'
        '</div>\n<figure class="g-figure rv">%s<figcaption><span>%s</span></figcaption></figure>\n</div>\n'
        '<nav class="toc rv" aria-label="On this page"><span class="toc-label">On this page:</span>'
        '<a href="#for-you">Is this for you?</a><a href="#first">Try this first</a><a href="#steps">The %d steps</a>'
        '<a href="#not-worked">If that did not work</a><a href="#stop">When to stop</a><a href="#faq">Questions</a></nav>\n'
        '</div></section>\n'
        % (crumbs((cat["name"], cat_anchor), (g["title"], None)), guide_no(g), cat["name"], T(g["h1"]), M(g["intro"]),
           T(PUB), time_tag(published), time_tag(updated), g["mins"],
           img(g["img"], g["alt"], "(min-width: 1000px) 480px, 100vw", eager=True), T(g["caption"]), n)
    )

    trio = (
        '<section class="trio" id="for-you"><div class="wrap">\n'
        '<div class="trio-card blush rv"><h2>This guide is for you if</h2><ul>%s</ul></div>\n'
        '<div class="trio-card cream rv" id="before"><h2>Before you start</h2><ul>%s</ul></div>\n'
        '<div class="trio-card plum on-dark rv" id="first"><h2>Try this first</h2><p>%s</p></div>\n'
        '</div></section>\n'
        % ("".join("<li>%s</li>" % M(x) for x in g["for_you"]), "".join("<li>%s</li>" % M(x) for x in g["before"]), M(g["first"]))
    )

    picker = ""
    if has_os:
        picker = ('<fieldset class="os-pick"><legend>Show steps for</legend>'
                  '<input type="radio" name="os" id="os-win" checked><label for="os-win">Windows 11</label>'
                  '<input type="radio" name="os" id="os-mac"><label for="os-mac">Mac</label></fieldset>')
    first_half = "".join(step_html(i + 1, s) for i, s in enumerate(steps[:half]))
    second_half = "".join(step_html(i + 1 + half, s) for i, s in enumerate(steps[half:]))
    steps_html = (
        '<section class="steps" id="steps"><div class="wrap">\n'
        '<div class="steps-head rv"><h2 class="h2">The %s steps</h2>%s</div>\n'
        '<ol class="step-list">\n%s</ol>\n</div></section>\n'
        '<section class="steps" aria-label="Steps %d to %d"><div class="wrap">\n'
        '<ol class="step-list" start="%d">\n%s</ol>\n</div></section>\n'
        % (NUMBER_WORDS[n], picker, first_half, half + 1, n, half + 1, second_half)
    )

    after = (
        '<section class="after" id="not-worked"><div class="wrap">\n'
        '<div class="after-list rv"><h2 class="h2-s">If that did not work</h2><ul>%s</ul></div>\n'
        '<div class="stop-box rv" id="stop"><p class="stop-tag">%sWhen to stop</p>'
        '<h2>Go to the manufacturer’s website if:</h2><ul>%s</ul>'
        '<p>Find the maker’s web address in the printer’s manual, on the box or on our '
        '<a href="%s">official websites page</a>. Use only the contact details shown on that official site.</p></div>\n'
        '</div></section>\n'
        % ("".join("<li>%s</li>" % M(x) for x in g["more"]), icon("stop", 22),
           "".join("<li>%s</li>" % M(x) for x in g["stop"]), RESOURCES_PATH)
    )

    related = "".join(
        '<li><a class="rel-card" href="/%s/"><span>Guide %s</span><strong>%s</strong></a></li>\n'
        % (r, guide_no(BY_SLUG[r]), T(BY_SLUG[r]["title"])) for r in g["related"])
    qa = (
        '<section class="qa" id="faq"><div class="wrap">\n<div class="qa-faq rv"><h2 class="h2-s">Questions</h2>\n%s</div>\n'
        '<div class="qa-rel rv" id="related"><h2 class="h2-s">Related guides</h2>\n<ul class="rel-list">\n%s</ul></div>\n'
        '</div></section>\n'
        % ("".join(faq_item(q, a, i == 0) for i, (q, a) in enumerate(g["faqs"])), related)
    )

    about = (
        '<section class="about-guide" aria-label="About this guide"><div class="wrap rv">\n'
        '<p><strong>About this guide.</strong> Written and published by %s, an independent publisher not connected to any printer maker. '
        'Setting names follow Windows 11 and current versions of macOS, iOS, Android and ChromeOS. '
        'First published %s; last updated %s.</p>\n'
        '<p>Spotted a mistake? <a href="/contact/">Report it</a> and name the step.</p>\n'
        '</div></section>\n' % (T(PUB), time_tag(published), time_tag(updated))
    )

    page("/%s/" % g["slug"], g.get("seo") or g["h1"].replace('"', ""), g["desc"],
         "<article>\n" + hero + trio + steps_html + after + qa + about + "</article>\n",
         active="guides", kind="article")


# -------------------------------------------------------- official websites
def resources():
    makers = "".join(
        '<li class="rv"><a class="res-card" href="%s" rel="noopener"><strong>%s</strong>'
        '<span>Official website: drivers, manuals, warranty</span><span class="host">%s%s</span></a></li>\n'
        % (url, T(name), host, icon("out", 14)) for name, url, host in C.MAKER_SITES)
    platforms = "".join(
        '<li class="rv"><a class="res-card" href="%s" rel="noopener"><strong>%s</strong>'
        '<span>%s</span><span class="host">%s%s</span></a></li>\n'
        % (url, T(name), T(what), host, icon("out", 14)) for name, what, url, host in C.PLATFORM_SITES)
    body = (
        '<section class="page-head"><div class="wrap rv">\n<div class="page-head-copy">%s'
        '<h1 class="h1">Official websites</h1>'
        '<p class="lede">Drivers, firmware, warranty and repairs come only from the company that made your printer. '
        'These are their official websites. We do not host any downloads.</p></div>\n'
        '<p class="note-box">We are not connected to any company listed here. Names are shown as plain text so that you can find the right site. '
        'Each link opens the company’s own website.</p>\n</div></section>\n'
        '<section class="res"><div class="wrap">\n<h2 class="ruled rv">Printer makers’ official websites</h2>\n'
        '<ul class="res-grid">\n%s</ul>\n'
        '<p class="res-foot rv">Printer not listed? Its manual, its box or the label on the printer names the maker. '
        'Search for the maker’s name with the words “official website”, and check the web address before you download anything.</p>\n'
        '</div></section>\n'
        '<section class="res alt"><div class="wrap">\n<h2 class="rv">From the maker of your computer or phone</h2>\n'
        '<ul class="res-grid">\n%s</ul>\n</div></section>\n'
        '<section class="safe"><div class="wrap">\n<div class="safe-copy rv">%s'
        '<h2 class="h2-s">Getting a driver safely</h2>'
        '<p>The company that made your printer offers its drivers at no charge. A site that asks you to phone a number or pay before a driver will install is not the maker.</p></div>\n'
        '<ol class="rv"><li>Use a link on this page, or type the maker’s address yourself.</li>'
        '<li>Check that the address bar shows the maker’s own website before you download.</li>'
        '<li>Search the maker’s site for your exact model number, found on the printer’s label.</li>'
        '<li>Pick the download for your system, for example Windows 11 or macOS.</li>'
        '<li>If an installer fails and shows a phone number, close it. Genuine installers do not ask you to phone anyone.</li></ol>\n'
        '</div></section>\n'
        % (crumbs(("Official websites", None)), makers, platforms,
           img("card-driver", "A laptop on a wooden desk beside a mug and a notebook", "(min-width: 900px) 520px, 100vw"))
    )
    page(RESOURCES_PATH, "Official websites of printer makers",
         "Links to the official websites of printer makers and of Microsoft, Apple and Google, plus how to get a printer driver safely. We host no downloads.",
         body, active="resources")


# -------------------------------------------------------------------- about
def about():
    body = (
        '<section class="about-hero"><div class="wrap">\n<div class="about-hero-copy rv">%s'
        '<h1 class="h1">A small library of printer guides, <span class="hl">written to be followed</span>.</h1>'
        '<p>Print Assist Guide publishes free, written guides for common printer jobs and problems. We explain what is going on, '
        'give the steps in a sensible order, and say clearly when it is time to go to the printer’s maker.</p></div>\n'
        '<figure class="rv">%s</figure>\n</div></section>\n'
        '<section class="band"><div class="wrap two-col">\n'
        '<div class="rv" id="publisher"><h2>Who publishes this site</h2>'
        '<p>Print Assist Guide is owned and published by %s. The publisher is responsible for every guide and every page on this website.</p>'
        '<p class="pub-box cream">%s</p></div>\n'
        '<div class="rv" id="paid-for"><h2>How the site is paid for</h2>'
        '<p>The publisher pays for the writing, the photos and the hosting. The guides are free to read.</p>'
        '<p>We buy ads on Google so that people searching for printer answers can find the guides. We do not sell products or services, '
        'we do not take money from printer makers, and we do not earn commission from links.</p>'
        '<p>If we ever show ads on these pages, they will be clearly labeled and this section will be updated first.</p></div>\n'
        '</div></section>\n'
        '<section class="std" id="standards"><div class="wrap">\n<h2 class="rv">Our editorial standards</h2>\n<ul class="std-grid">\n'
        '<li class="rv"><div class="std-card"><strong>Checked against official help</strong><span>Before a guide is published, its Windows, macOS, iOS, Android and ChromeOS steps are checked against those companies’ own help pages.</span></div></li>\n'
        '<li class="rv"><div class="std-card"><strong>Plain English, safest step first</strong><span>Short sentences, no jargon without an explanation, and steps ordered from the least risky to the most involved.</span></div></li>\n'
        '<li class="rv"><div class="std-card"><strong>Dated and kept current</strong><span>Every guide shows when it was first published and last updated. When we learn that a menu has changed, we update the guide.</span></div></li>\n'
        '<li class="rv"><div class="std-card"><strong>Corrections are welcome</strong><span>Readers can report an error on the <a href="/contact/">contact page</a>. We check each report and fix the guide if it is wrong.</span></div></li>\n'
        '</ul>\n</div></section>\n'
        '<section class="not-do on-dark"><div class="wrap">\n<div class="not-do-copy rv"><h2 class="h2-s">What this site does not do</h2>'
        '<p>We publish written guides and nothing else. If someone claiming to be from Print Assist Guide calls you or asks for money, it is not us.</p></div>\n'
        '<ul class="not-list rv"><li>No phone line or call-backs</li><li>No live chat and no help by email</li>'
        '<li>No remote access to your devices</li><li>No repairs, sales or paid plans</li>'
        '<li>No software or driver downloads</li><li>No connection to any printer maker</li></ul>\n'
        '</div></section>\n'
        '<section class="indep"><div class="wrap rv">\n<div class="indep-copy"><h2 class="h2-s">Independence</h2>'
        '<p>Print Assist Guide is not affiliated with, approved by or paid by any printer manufacturer. We name brands only so that you can tell '
        'whether a guide fits your printer. We never use their logos or colors.</p></div>\n'
        '<a class="btn btn-plum" href="/contact/">Suggest a guide</a>\n</div></section>\n'
        % (crumbs(("About", None)), img("about", "A woman working on a laptop in a bright living room", "(min-width: 1000px) 520px, 100vw", eager=True),
           T(PUB), publisher_block("Telephone: None. We do not take phone calls."))
    )
    page("/about/", "About the publisher",
         "Who publishes Print Assist Guide, how the site is paid for, our editorial standards, what the site does not do, and our independence from printer makers.",
         body, active="about")


# ------------------------------------------------------------------ contact
def contact():
    body = (
        '<section class="page-head"><div class="wrap rv">\n<div class="page-head-copy">%s'
        '<h1 class="h1">Suggest a guide or report an error</h1>'
        '<p class="lede">Tell us which guide you would like to see next, or point out a step that is wrong or out of date. '
        'Every message is read by the publisher.</p></div>\n'
        '<div class="notice" role="note">%s<p><strong>We cannot give individual help.</strong> We do not answer printer questions by email, phone or chat, '
        'and we never connect to anyone’s computer. Good suggestions become new guides that everyone can read.</p></div>\n'
        '</div></section>\n'
        '<section class="contact"><div class="wrap">\n'
        '<form class="form rv" action="/contact.php" method="post">\n'
        '<fieldset><legend>What is this about?</legend>'
        '<label class="choice"><input type="radio" name="topic" value="suggest" checked>Suggest a new guide</label>'
        '<label class="choice"><input type="radio" name="topic" value="error">Report an error in a guide</label></fieldset>\n'
        '<div class="field-row"><label class="field">Your name (optional)<input type="text" name="name" autocomplete="name" maxlength="80"></label>'
        '<label class="field">Email (optional)<input type="email" name="email" autocomplete="email" maxlength="120"></label>'
        '<label class="field">Which guide? (optional)<input type="text" name="guide" maxlength="200" placeholder="%s/printer-offline/"></label></div>\n'
        '<label class="field">Your message<textarea name="message" rows="4" maxlength="4000" required></textarea>'
        '<span class="hint">Please do not include passwords, account numbers or other private details.</span></label>\n'
        '<div class="hp" aria-hidden="true"><label>Leave this field empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>\n'
        '<p class="form-note">We use your message only to improve the guides, and delete it within %d months. Email is optional and is used only if we need to ask about your report. '
        'See our <a href="/privacy-policy/">Privacy Policy</a>.</p>\n'
        '<button class="btn btn-plum" type="submit">Send message</button>\n</form>\n'
        '<aside class="aside rv">%s\n'
        '<div class="aside-box"><h2>Publisher</h2>%s</div>\n'
        '<div class="aside-box oat"><h2>What happens next</h2><ol><li>We read every message.</li>'
        '<li>Error reports are checked against official help pages, and the guide is fixed if needed.</li>'
        '<li>Popular suggestions are added to the list of guides to write.</li></ol></div>\n'
        '<div class="aside-box dark on-dark"><strong>Need an answer for your printer today?</strong> Use your printer maker’s own website. '
        'Our <a href="%s">official websites page</a> lists them.</div>\n'
        '</aside>\n</div></section>\n'
        % (crumbs(("Contact", None)), icon("info", 26, 2.2), C.SITE_URL, C.MESSAGE_RETENTION_MONTHS,
           img("reading", "A man reading a printed page at a kitchen table", "(min-width: 900px) 380px, 100vw"),
           publisher_block(), RESOURCES_PATH)
    )
    page("/contact/", "Suggest a guide or report an error",
         "Suggest a new printer guide or report an error in one. Print Assist Guide does not give individual help by email, phone, chat or remote access.",
         body, active="contact")

    page("/contact/thanks/", "Message sent",
         "Thank you. Your message to Print Assist Guide has been sent. We read every message and use it to improve the guides.",
         '<section class="simple"><div class="wrap">%s<h1 class="h1">Thank you. Your message has been sent.</h1>'
         '<p>We read every message. We cannot reply with individual help, but error reports are checked and good suggestions become new guides.</p>'
         '<div class="btn-row"><a class="btn btn-plum" href="/guides/">Browse the guides</a></div></div></section>\n'
         % crumbs(("Contact", "/contact/"), ("Message sent", None)),
         active="contact", noindex=True)

    page("/contact/not-sent/", "Message not sent",
         "Your message to Print Assist Guide was not sent. See the likely reasons and go back to the form to try again.",
         '<section class="simple"><div class="wrap">%s<h1 class="h1">Your message was not sent</h1>'
         '<p>Nothing was sent. The likely reasons are:</p>'
         '<ul><li>The message box was empty or very short.</li>'
         '<li>More than %d messages came from your connection in the last hour. Please try again later.</li>'
         '<li>Our mail system was busy. Please try again in a few minutes.</li></ul>'
         '<div class="btn-row"><a class="btn btn-plum" href="/contact/">Back to the form</a></div></div></section>\n'
         % (crumbs(("Contact", "/contact/"), ("Message not sent", None)), C.FORM_MAX_PER_HOUR),
         active="contact", noindex=True)


# -------------------------------------------------------------- legal pages
def clause(heading, blocks):
    wide = len(blocks) >= 4   # a long clause spans the page, with its paragraphs in two columns
    out = ['<div class="cl%s rv"><h2>%s</h2>' % (" cl-wide" if wide else "", T(heading))]
    if wide:
        out.append('<div class="cl-cols">')
    for b in blocks:
        if isinstance(b, tuple) and b[0] == "ul":
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % M(i) for i in b[1]))
        else:
            out.append("<p>%s</p>" % M(b))
    if wide:
        out.append("</div>")
    out.append("</div>\n")
    return "".join(out)


def legal_head(doc, crumb):
    return (
        '<section class="legal-head"><div class="wrap rv">\n<div class="legal-head-copy">%s<h1 class="h1">%s</h1><p>%s</p></div>\n'
        '<p class="glance"><strong>%s</strong>%s</p>\n</div></section>\n'
        % (crumbs((crumb, None)), T(doc["title"]), T(doc["sub"]), T(doc["glance"][0]), T(doc["glance"][1]))
    )


def groups_html(groups, start=0):
    out = []
    for i, group in enumerate(groups):
        alt = " alt" if (i + start) % 2 == 1 else ""
        out.append('<section class="clauses%s"><div class="wrap">\n%s</div></section>\n'
                   % (alt, "".join(clause(h, blocks) for h, blocks in group)))
    return "".join(out)


def legal_pages():
    ctx = {
        "pub": PUB, "addr": ADDR, "email": C.CONTACT_EMAIL, "domain": C.DOMAIN,
        "effective": nice_date(C.POLICY_EFFECTIVE), "months": C.MESSAGE_RETENTION_MONTHS,
        "max_per_hour": C.FORM_MAX_PER_HOUR, "partner": C.GOOGLE_PARTNER_SITES_URL,
        "ads_settings": C.GOOGLE_ADS_SETTINGS_URL, "ad_center": C.GOOGLE_MY_AD_CENTER_URL,
    }

    d = legal_text.disclaimer(ctx)
    page("/disclaimer/", d["title"], d["desc"], legal_head(d, "Disclaimer") + groups_html(d["groups"]))

    t = legal_text.terms(ctx)
    page("/terms-of-service/", t["title"], t["desc"], legal_head(t, "Terms of Service") + groups_html(t["groups"]))

    p = legal_text.privacy(ctx)
    ch = p["choices"]
    choices = (
        '<section class="choices on-dark" id="choices"><div class="wrap">\n'
        '<div class="choices-copy rv"><h2 class="h2-s">%s</h2>%s</div>\n'
        '<div class="switch-box glass rv"><p class="eyebrow">%s</p>'
        '<p id="ad-status" role="status">%s</p>'
        '<button class="btn" type="button" id="ad-toggle" hidden>Turn off personalized advertising</button></div>\n'
        '</div></section>\n'
        % (T(ch["h"]), "".join("<p>%s</p>" % M(x) for x in ch["p"]), T(ch["label"]), T(ch["nojs"]))
    )
    page("/privacy-policy/", p["title"], p["desc"],
         legal_head(p, "Privacy Policy") + groups_html(p["groups_before"]) + choices + groups_html(p["groups_after"], 1))


def not_found():
    page("/404.html", "Page not found",
         "That page is not on Print Assist Guide. Browse all 20 printer guides or go back to the home page.",
         '<section class="simple"><div class="wrap"><h1 class="h1">That page is not here</h1>'
         '<p>The address may be mistyped, or the page may have moved. These will get you back on track:</p>'
         '<ul><li><a href="/guides/">All 20 printer guides</a></li><li><a href="/#decoder">The message decoder</a></li>'
         '<li><a href="/">The home page</a></li></ul></div></section>\n',
         noindex=True)


# ------------------------------------------------------------ static assets
def fill(text, values):
    for key, value in values.items():
        text = text.replace("{{%s}}" % key, value)
    left = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if left:
        sys.exit("Unfilled value(s) %s" % ", ".join(sorted(set(left))))
    return text


def copy_assets():
    global ASSET_V
    assets = OUT / "assets"
    (assets / "css").mkdir(parents=True, exist_ok=True)
    (assets / "js").mkdir(parents=True, exist_ok=True)
    (assets / "fonts").mkdir(parents=True, exist_ok=True)

    css = (SRC / "css" / "site.css").read_text(encoding="utf-8")
    if PENDING:
        css += ("\n/* Shown only while the publisher details are missing. */\n"
                ".preview-bar { margin: 0; padding: 8px 24px; background: #221D18; color: #F6F1E7; font-size: 14px; font-weight: 700; text-align: center; }\n")
    (assets / "css" / "site.css").write_text(css, encoding="utf-8")

    js = fill((SRC / "js" / "site.js").read_text(encoding="utf-8"), {
        "GTM_ID": C.GTM_ID,
        "OPT_OUT_KEY": C.OPT_OUT_STORAGE_KEY,
        "CONSENT_REGIONS": ",\n    ".join(
            ", ".join("'%s'" % r for r in C.CONSENT_DENIED_REGIONS[i:i + 11])
            for i in range(0, len(C.CONSENT_DENIED_REGIONS), 11)),
    })
    (assets / "js" / "site.js").write_text(js, encoding="utf-8")
    ASSET_V = hashlib.sha1((css + js).encode("utf-8")).hexdigest()[:8]

    for f in sorted((SRC / "fonts").iterdir()):
        shutil.copy2(f, assets / "fonts" / f.name)

    php = fill((SRC / "contact.php").read_text(encoding="utf-8"), {
        "CONTACT_EMAIL": C.CONTACT_EMAIL, "BRAND": C.BRAND,
        "FORM_MAX_PER_HOUR": str(int(C.FORM_MAX_PER_HOUR)),
        "MESSAGE_RETENTION_MONTHS": str(int(C.MESSAGE_RETENTION_MONTHS)),
    })
    (OUT / "contact.php").write_text(php, encoding="utf-8")

    ht = fill((SRC / "htaccess.txt").read_text(encoding="utf-8"), {
        "DOMAIN": C.DOMAIN, "DOMAIN_RE": re.escape(C.DOMAIN),
    })
    (OUT / ".htaccess").write_text(ht, encoding="utf-8")

    for name in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"):
        shutil.copy2(SRC / "static" / name, OUT / name)
    shutil.copy2(SRC / "static" / "og.jpg", assets / "img" / "og.jpg")


def write_robots_and_sitemap():
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % C.SITE_URL, encoding="utf-8")
    urls = "".join("  <url><loc>%s%s</loc><lastmod>%s</lastmod></url>\n" % (C.SITE_URL, path, C.LAST_UPDATED)
                   for path, indexable in PAGES if indexable)
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls,
        encoding="utf-8")


# --------------------------------------------------------------------- main
def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    build_images()
    copy_assets()

    home()
    guides_index()
    for g in GUIDES:
        guide_page(g)
    resources()
    about()
    contact()
    legal_pages()
    not_found()
    write_robots_and_sitemap()

    print("Built %d pages into %s" % (len(PAGES), OUT))
    print("Google Tag Manager: %s" % (C.GTM_ID or "off (GTM_ID is empty)"))
    if PENDING:
        print("\n*** NOT READY TO GO LIVE ***")
        print("PUBLISHER_NAME and PUBLISHER_ADDRESS in tools/site_config.py are empty.")
        print("Pages show a placeholder and a preview bar, and carry noindex, until you fill them in and build again.")


if __name__ == "__main__":
    main()
