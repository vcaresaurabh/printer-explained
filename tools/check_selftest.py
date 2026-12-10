#!/usr/bin/env python3
"""Proves that tools/check.py really catches rule breaks.

    python3 tools/check_selftest.py

For each case it plants one violation in a built file, runs check.py, confirms
the run FAILS with the expected message, and puts the file back. Run it after
changing check.py. public/ is left exactly as it was.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public"
CHECK = [sys.executable, str(ROOT / "tools" / "check.py")]

# (file in public/, text to find, replacement, a phrase the failure report must contain)
CASES = [
    ("about/index.html", "<h2>Who publishes this site</h2>", '<h2>Who publishes this site</h2><a href="tel:+18005550199">Ring us</a>', "link type not allowed"),
    ("about/index.html", "<h2>Who publishes this site</h2>", "<h2>Who publishes this site</h2><p>Phone 1-800-555-0199 today</p>", "looks like a phone number"),
    ("about/index.html", "<h2>Who publishes this site</h2>", "<h2>Who publishes this site</h2><p>Call now for technical support</p>", "banned wording"),
    ("about/index.html", "<h2>Who publishes this site</h2>", "<h2>Who publishes this site</h2><p>Only $49.99</p>", "looks like a price"),
    ("about/index.html", "<h2>Who publishes this site</h2>", "<h2>Who publishes this site</h2><p>Rated 4.9 stars by customers</p>", "banned wording"),
    ("about/index.html", "<h2>Who publishes this site</h2>", "<h2>Who publishes this site</h2><p>Hosted by [HOSTING PROVIDER]</p>", "leftover placeholder"),
    ("index.html", "</head>", '<script src="https://example.com/x.js"></script></head>', "exactly one <script>"),
    ("index.html", "</head>", "<script>window.x=1</script></head>", "exactly one <script>"),
    ("index.html", '<p class="hero-sub rv">', '<p class="hero-sub rv" style="color:red">', "inline style"),
    ("index.html", '<p class="hero-sub rv">', '<p class="hero-sub rv" onclick="go()">', "inline event handler"),
    ("index.html", "</head>", '<meta http-equiv="refresh" content="0;url=https://example.com/"></head>', "meta refresh"),
    ("guides/index.html", '<h1 class="h1">', '<img src="https://example.com/p.png" alt="" width="1" height="1" loading="lazy"><h1 class="h1">', "not served from this site"),
    ("guides/index.html", 'href="/printer-offline/"', 'href="/printer-ofline/"', "broken internal link"),
    ("guides/index.html", '<h1 class="h1">', '<a href="https://example.com/" rel="noopener">x</a><h1 class="h1">', "not on the allowed list"),
    ("guides/index.html", '<h1 class="h1">', '<a href="/assets/driver.exe">x</a><h1 class="h1">', "downloadable file"),
    ("contact/index.html", "It is not affiliated with, approved by or paid by any printer manufacturer.", "It works with every printer manufacturer.", "independence statement"),
    ("contact/index.html", "Telephone: None</p>", "Telephone: on request</p>", "publisher block"),
    ("printer-offline/index.html", 'id="stop"', 'id="halt"', "#stop"),
    ("printer-offline/index.html", '<p class="g-meta">Published by', '<p class="g-meta">Brought to you by', "'Published by'"),
    ("printer-offline/index.html", "official websites page</a>. Use only", "maker list</a>. Use only", "When to stop"),
    ("privacy-policy/index.html", "delete it within", "keep it for", "the policy no longer mentions"),
    ("assets/js/site.js", "'use strict';", "'use strict'; window.open('https://example.com/');", "not allowed here"),
    ("assets/js/site.js", "if (!GTM_ID || gpc || optedOut()) {", "if (!GTM_ID) {", "site.js is missing"),
    ("assets/js/site.js", "'use strict';", "'use strict'; if (/bot/i.test(navigator.userAgent)) { return; }", "not allowed here"),
    (".htaccess", "RewriteEngine On", "RewriteEngine On\n  RewriteCond %{HTTP_USER_AGENT} AdsBot [NC]", "cloaking"),
    (".htaccess", "script-src 'self'", "script-src 'self' 'unsafe-inline'", "inline code"),
    ("contact.php", "const MAX_PER_HOUR = ", "const MAX_PER_HOUR = 9", "contact.php is missing"),
    ("robots.txt", "Allow: /", "Disallow: /", "robots.txt"),
]


def main():
    base = subprocess.run(CHECK, capture_output=True, text=True)
    if base.returncode != 0:
        sys.exit("check.py must pass before the self-test can run:\n" + base.stdout)

    missed = []
    for rel, find, repl, expect in CASES:
        path = OUT / rel
        original = path.read_text(encoding="utf-8")
        if find not in original:
            missed.append("%s: text to replace was not found (%r)" % (rel, find[:40]))
            continue
        try:
            path.write_text(original.replace(find, repl, 1), encoding="utf-8")
            r = subprocess.run(CHECK, capture_output=True, text=True)
            if r.returncode == 0 or expect not in r.stdout:
                missed.append("%s: planted %r but check.py did not report %r" % (rel, repl[:60], expect))
        finally:
            path.write_text(original, encoding="utf-8")

    after = subprocess.run(CHECK, capture_output=True, text=True)
    if after.returncode != 0:
        sys.exit("public/ was not restored correctly:\n" + after.stdout)
    if missed:
        print("SELF-TEST FAILED: %d of %d planted problems were not caught\n" % (len(missed), len(CASES)))
        for m in missed:
            print("  - " + m)
        sys.exit(1)
    print("PASS  check.py caught all %d planted problems, and public/ is unchanged." % len(CASES))


if __name__ == "__main__":
    main()
