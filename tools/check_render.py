#!/usr/bin/env python3
"""Browser checks for the built site in public/ (optional, slower).

    pip install playwright            # once
    python3 tools/check_render.py     # uses an installed Chrome/Chromium
    python3 tools/check_render.py --shots /tmp/shots   # also save screenshots
    python3 tools/check_render.py --axe path/to/axe.min.js   # accessibility scan

Opens every page in a real browser, served locally with the same
Content-Security-Policy header that .htaccess sends, and checks:

  * no page asks any other website for anything (no external requests)
  * no console errors and no Content-Security-Policy violations
  * every section is at most about one screen tall (720px) at 1440x900
    and 1536x800
  * no sideways scrolling on 390px, 360px and 320px-wide phones
  * with JavaScript switched off: content is visible and the menu, FAQs,
    guide filter, Windows/Mac switch and flip cards still work
"""

import argparse
import asyncio
import functools
import http.server
import os
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public"
SECTION_LIMIT = 720      # target height of a section, in px
SECTION_TOLERANCE = 24   # "about": a section up to 744px passes
VIEWPORTS = [(1440, 900), (1536, 800)]
PHONE = (390, 844)
NARROW = [(390, 844), (360, 780), (320, 640)]   # phone widths checked for sideways scrolling

failures = []
notes = []


def csp_from_htaccess():
    text = (OUT / ".htaccess").read_text(encoding="utf-8")
    m = re.search(r'^\s*Header always set Content-Security-Policy "([^"]+)"', text, re.M)
    return m.group(1) if m else ""


class Handler(http.server.SimpleHTTPRequestHandler):
    csp = ""

    def end_headers(self):
        if self.csp:
            self.send_header("Content-Security-Policy", self.csp)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        if code == 404 and (OUT / "404.html").is_file():
            body = (OUT / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser closed the page before the file finished; harmless

    def log_message(self, *args):
        pass


def serve():
    Handler.csp = csp_from_htaccess()
    handler = functools.partial(Handler, directory=str(OUT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def page_urls():
    urls = []
    for f in sorted(OUT.rglob("*.html")):
        rel = "/" + f.relative_to(OUT).as_posix()
        urls.append(rel[:-len("index.html")] if rel.endswith("/index.html") else rel)
    return urls


async def launch(p):
    args = ["--no-sandbox", "--disable-background-networking", "--disable-sync", "--no-first-run", "--disable-component-update"]
    tries = [dict(), dict(channel="chrome"), dict(channel="msedge")]
    for path in (os.environ.get("CHROME_PATH"), "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if path and Path(path).exists():
            tries.insert(0, dict(executable_path=path))
    last = None
    for kw in tries:
        try:
            return await p.chromium.launch(args=args, **kw)
        except Exception as e:  # try the next browser
            last = e
    sys.exit("No Chrome or Chromium found. Install one, or run: playwright install chromium\n%s" % last)


SCROLL_THROUGH = """async () => {
  const step = Math.round(window.innerHeight * 0.8);
  for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
    window.scrollTo(0, y);
    await new Promise(r => setTimeout(r, 40));
  }
  window.scrollTo(0, document.documentElement.scrollHeight);
  await new Promise(r => setTimeout(r, 120));
  await Promise.all(Array.from(document.images).map(i => i.complete ? null : new Promise(r => { i.onload = i.onerror = r; })));
}"""

MEASURE = """() => Array.from(document.querySelectorAll('main section')).filter(s => !s.parentElement.closest('section')).map(s => ({
  name: s.id || s.className || s.getAttribute('aria-label') || 'section',
  h: Math.round(s.getBoundingClientRect().height)
}))"""

OVERFLOW = """() => {
  const w = document.documentElement.clientWidth;
  const wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.right > w + 1 && getComputedStyle(el).position !== 'fixed') {
      let clipped = false;
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
        const o = getComputedStyle(p);
        if (o.overflowX !== 'visible' || o.overflow !== 'visible') { clipped = true; break; }
      }
      if (!clipped) wide.push((el.className || el.tagName) + ' right=' + Math.round(r.right));
    }
  }
  return { scrollWidth: document.documentElement.scrollWidth, width: w, wide: wide.slice(0, 5) };
}"""

FAINT = """() => Array.from(document.querySelectorAll('main *')).filter(el => {
  const r = el.getBoundingClientRect();
  if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) return false;
  return parseFloat(getComputedStyle(el).opacity) < 0.99 && !el.closest('.how-bg, [aria-hidden=true]') && !el.matches('.how-bg, .flip-toggle, input');
}).map(el => el.className || el.tagName).slice(0, 5)"""


async def check_desktop(browser, base, url, shots):
    for (w, h) in VIEWPORTS:
        ctx = await browser.new_context(viewport={"width": w, "height": h})
        page = await ctx.new_page()
        errors, outside = [], []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) and not r.url.startswith("data:") else None)
        resp = await page.goto(base + url, wait_until="load")
        if url != "/404.html" and (resp is None or resp.status != 200):
            failures.append("%s: HTTP status %s" % (url, resp.status if resp else "none"))
        await page.evaluate(SCROLL_THROUGH)
        for s in await page.evaluate(MEASURE):
            if s["h"] > SECTION_LIMIT + SECTION_TOLERANCE:
                failures.append("%s @%dx%d: section '%s' is %dpx tall (limit about %dpx)" % (url, w, h, s["name"], s["h"], SECTION_LIMIT))
            elif s["h"] > SECTION_LIMIT:
                notes.append("%s @%dx%d: section '%s' is %dpx, slightly over %dpx" % (url, w, h, s["name"], s["h"], SECTION_LIMIT))
        if errors:
            failures.append("%s @%dx%d: console errors: %s" % (url, w, h, "; ".join(errors[:3])))
        if outside:
            failures.append("%s: requested another website: %s" % (url, ", ".join(sorted(set(outside))[:3])))
        broken = await page.evaluate("() => Array.from(document.images).filter(i => !i.naturalWidth).map(i => i.currentSrc || i.src)")
        if broken:
            failures.append("%s: image did not load: %s" % (url, broken[:3]))
        if shots and (w, h) == VIEWPORTS[0]:
            await page.emulate_media(reduced_motion="reduce")
            name = (url.strip("/").replace("/", "_") or "home") + ".png"
            await page.screenshot(path=str(Path(shots) / name), full_page=True)
        await ctx.close()


async def check_phone(browser, base, url, shots):
    for (w, h) in NARROW:
        ctx = await browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=2)
        page = await ctx.new_page()
        await page.goto(base + url, wait_until="load")
        await page.evaluate(SCROLL_THROUGH)
        o = await page.evaluate(OVERFLOW)
        if o["scrollWidth"] > o["width"] + 1 or o["wide"]:
            failures.append("%s @%dpx: sideways overflow (page %dpx wide in a %dpx screen) %s" % (url, w, o["scrollWidth"], o["width"], o["wide"]))
        if shots and (w, h) == PHONE:
            await page.emulate_media(reduced_motion="reduce")
            name = (url.strip("/").replace("/", "_") or "home") + "-phone.png"
            await page.screenshot(path=str(Path(shots) / name), full_page=True)
        await ctx.close()


async def check_without_javascript(browser, base):
    """The interactive parts are HTML and CSS only; prove it with scripts switched off."""
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    page = await ctx.new_page()

    async def visible(sel):
        return await page.locator(sel).first.is_visible()

    def expect(cond, what):
        if not cond:
            failures.append("without JavaScript: " + what)

    # Home: text is readable at the top and after scrolling to the end; a flip card turns over.
    await page.goto(base + "/", wait_until="load")
    expect(await visible("h1"), "home heading is not visible")
    await page.mouse.wheel(0, 20000)
    await page.wait_for_timeout(500)
    box = await page.locator(".who-right .faq summary").nth(1).bounding_box()
    expect(box is not None, "home questions are not rendered")
    await page.locator(".who-right .faq summary").nth(1).click()
    expect(await visible(".who-right .faq:nth-of-type(2) p"), "FAQ does not open")
    await page.goto(base + "/#decoder", wait_until="load")
    await page.mouse.move(5, 5)
    await page.locator("#flip-offline").focus()
    await page.keyboard.press("Space")
    await page.wait_for_timeout(1000)
    expect(await page.locator("#flip-offline").is_checked(), "flip card checkbox does not toggle")
    back = page.locator("#flip-offline + .flip .back a")
    await back.click(timeout=4000)
    expect(page.url.rstrip("/").endswith("/printer-offline"), "flip card back link does not open its guide (%s)" % page.url)

    # Guide: Windows/Mac switch.
    await page.goto(base + "/printer-offline/", wait_until="load")
    expect(await visible(".os-win") and not await visible(".os-mac"), "guide should start on the Windows steps")
    await page.locator("label[for=os-mac]").click()
    expect(await visible(".os-mac") and not await visible(".os-win"), "Mac steps do not show after choosing Mac")
    expect(await page.locator(".step").count() == 6, "guide steps missing")

    # Guides index: category filter.
    await page.goto(base + "/guides/", wait_until="load")
    await page.locator("label[for=cat-fix]").click()
    expect(not await visible("#setting-up") and await visible("#fixing-a-problem"), "guide filter does not hide the other category")
    await page.locator("label[for=cat-all]").click()
    expect(await visible("#setting-up"), "guide filter 'All' does not restore the list")

    # Privacy page: honest fallback text, switch hidden.
    await page.goto(base + "/privacy-policy/", wait_until="load")
    expect("needs JavaScript" in (await page.locator("#ad-status").inner_text()), "privacy switch fallback text missing")
    expect(not await visible("#ad-toggle"), "privacy switch button should stay hidden without JavaScript")
    await ctx.close()

    # Phone menu (details/summary).
    ctx = await browser.new_context(viewport={"width": PHONE[0], "height": PHONE[1]}, java_script_enabled=False)
    page = await ctx.new_page()
    await page.goto(base + "/about/", wait_until="load")
    await page.locator(".menu summary").click()
    expect(await page.locator(".menu .nav a").first.is_visible(), "phone menu does not open")
    await ctx.close()


async def check_script_behaviour(browser, base):
    """The one script: opt-out switch, Global Privacy Control and mouse motion."""
    def expect(cond, what):
        if not cond:
            failures.append("script: " + what)

    ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
    page = await ctx.new_page()
    await page.goto(base + "/privacy-policy/#choices", wait_until="load")
    status = page.locator("#ad-status")
    button = page.locator("#ad-toggle")
    expect("not limited" in await status.inner_text(), "default status text wrong")
    await button.click()
    expect("turned off" in await status.inner_text(), "status does not change after opting out")
    expect(await page.evaluate("() => Object.keys(localStorage).length") == 1, "opt-out must store exactly one item")
    await page.reload(wait_until="load")
    expect("turned off" in await status.inner_text(), "opt-out is not remembered")
    await button.click()
    expect(await page.evaluate("() => Object.keys(localStorage).length") == 0, "opting back in must remove the stored item")
    expect(await page.evaluate("() => document.cookie") == "", "the site must not set cookies")
    expect(await page.evaluate("() => typeof window.dataLayer") == "undefined", "Tag Manager must not start when GTM_ID is empty")

    await page.goto(base + "/", wait_until="load")
    await page.mouse.move(1100, 420)
    await page.wait_for_timeout(200)
    mx = await page.evaluate("() => getComputedStyle(document.querySelector('[data-pointer-stage]')).getPropertyValue('--mx')")
    expect(mx.strip() not in ("", "0"), "hero does not follow the mouse")
    await ctx.close()

    ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', { get: () => true });")
    page = await ctx.new_page()
    await page.goto(base + "/privacy-policy/#choices", wait_until="load")
    expect("Global Privacy Control" in await page.locator("#ad-status").inner_text(), "GPC is not recognised")
    expect(not await page.locator("#ad-toggle").is_visible(), "button should be hidden when GPC is on")
    await ctx.close()


async def check_tag_loader(browser, base):
    """Give the script a test container ID and prove the loader obeys every rule, under the real CSP."""
    def expect(cond, what):
        if not cond:
            failures.append("tag loader: " + what)

    js = (OUT / "assets" / "js" / "site.js").read_text(encoding="utf-8")
    if "var GTM_ID = '';" not in js:
        notes.append("tag loader test skipped: a real GTM_ID is set")
        return
    test_js = js.replace("var GTM_ID = '';", "var GTM_ID = 'GTM-TEST000';")
    key = re.search(r"var OPT_OUT_KEY = '([^']+)'", js).group(1)

    async def run(gpc=False, opted_out=False):
        ctx = await browser.new_context()
        outside, errors = [], []

        async def route(r):
            url = r.request.url
            if "/assets/js/site.js" in url:
                await r.fulfill(content_type="text/javascript", body=test_js)
            elif url.startswith(base):
                await r.continue_()
            else:
                outside.append(url)          # never reaches the internet
                await r.fulfill(content_type="text/javascript", body="")
        await ctx.route("**/*", route)
        if gpc:
            await ctx.add_init_script("Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', { get: () => true });")
        if opted_out:
            await ctx.add_init_script("try { localStorage.setItem('%s', '1'); } catch (e) {}" % key)
        page = await ctx.new_page()
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        await page.goto(base + "/", wait_until="load")
        await page.wait_for_timeout(300)
        layer = await page.evaluate("() => window.dataLayer ? window.dataLayer.map(x => Array.from(x.length !== undefined ? x : [x])) : null")
        await ctx.close()
        return outside, layer, errors

    outside, layer, errors = await run()
    expect(outside == ["https://www.googletagmanager.com/gtm.js?id=GTM-TEST000"], "with an ID set it should request only gtm.js, got %s" % outside)
    expect(not errors, "the Content-Security-Policy blocked Tag Manager: %s" % errors[:2])
    expect(bool(layer) and len(layer) >= 3 and layer[0][:2] == ["consent", "default"] and layer[0][2].get("ad_storage") == "denied"
           and "GB" in layer[0][2].get("region", []) and layer[1][2].get("ad_storage") == "granted" and "region" not in layer[1][2]
           and layer[2][0].get("event") == "gtm.js",
           "consent defaults must be pushed before the container starts: %s" % layer)
    outside, layer, errors = await run(gpc=True)
    expect(outside == [] and layer is None, "must not load Tag Manager when Global Privacy Control is on")
    outside, layer, errors = await run(opted_out=True)
    expect(outside == [] and layer is None, "must not load Tag Manager after the visitor opts out")


async def run_axe(browser, base, axe_path, urls):
    source = Path(axe_path).read_text(encoding="utf-8")
    for url in urls:
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce", bypass_csp=True)
        page = await ctx.new_page()
        await page.goto(base + url, wait_until="load")
        await page.evaluate(SCROLL_THROUGH)
        await page.add_script_tag(content=source)
        result = await page.evaluate("() => axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] })")
        for v in result["violations"]:
            targets = "; ".join(str(n["target"]) for n in v["nodes"][:3])
            failures.append("accessibility %s: %s (%s) %s" % (url, v["id"], v["impact"], targets))
        await ctx.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", help="folder for full-page screenshots")
    ap.add_argument("--axe", help="path to axe.min.js for a WCAG 2.1 AA scan")
    args = ap.parse_args()
    if not OUT.is_dir():
        sys.exit("public/ does not exist. Run: python3 tools/build.py")
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        sys.exit("Playwright is missing. Install it with:  pip install playwright")
    if args.shots:
        Path(args.shots).mkdir(parents=True, exist_ok=True)

    server = serve()
    base = "http://127.0.0.1:%d" % server.server_address[1]
    urls = page_urls()
    async with async_playwright() as p:
        browser = await launch(p)
        for url in urls:
            await check_desktop(browser, base, url, args.shots)
            await check_phone(browser, base, url, args.shots)
        await check_without_javascript(browser, base)
        await check_script_behaviour(browser, base)
        await check_tag_loader(browser, base)
        if args.axe:
            await run_axe(browser, base, args.axe, urls)
        await browser.close()
    server.shutdown()

    print("Opened %d pages at %s and phone widths %s, with the site's Content-Security-Policy applied." % (
        len(urls), ", ".join("%dx%d" % v for v in VIEWPORTS), ", ".join("%dpx" % v[0] for v in NARROW)))
    for n in notes:
        print("NOTE  " + n)
    if failures:
        print("\nFAILED: %d problem(s)\n" % len(failures))
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print("PASS  no external requests, no console or CSP errors, section heights, phone widths, no-JavaScript use, opt-out and tag loader.")
    if args.axe:
        print("PASS  accessibility scan (axe, WCAG 2.1 A and AA): no violations on %d pages." % len(urls))


if __name__ == "__main__":
    asyncio.run(main())
