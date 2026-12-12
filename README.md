# Print Assist Guide

Source and built site for **printassistguide.com**: an independent library of 20 written printer guides in plain English.

The site is a publisher of written guides and nothing else. It has no phone number, no chat, no remote access, no email help desk, no sales and no hosted downloads. The checks in `tools/` enforce that mechanically, so a later edit cannot quietly break it.

## Status

The publisher details are filled in (`PUBLISHER_NAME` and `PUBLISHER_ADDRESS` in `tools/site_config.py`), so the site builds as a normal, indexable site and `python3 tools/check.py --release` passes.

If either value is ever emptied, the build falls back to a preview: every page shows a bracketed placeholder and a dark "Preview build" bar, carries `noindex`, and `--release` fails. Do not point ads at a preview build. Google's policies require the advertiser's identity to be clear on the site.

## What is in this repository

| Path | What it is |
| --- | --- |
| `public/` | The finished site. Upload the **contents** of this folder to `public_html`. |
| `tools/site_config.py` | The one file to edit: publisher, GTM ID, dates, retention period, allowed outside links. |
| `tools/guides_data.py` | The 20 guides as plain data. |
| `tools/legal_text.py` | Disclaimer, Privacy Policy and Terms wording. |
| `tools/build.py` | Builds `public/` from the above and from `src/`. |
| `tools/check.py` | Compliance and quality checks on the built files. Run after every build. |
| `tools/check_selftest.py` | Proves `check.py` really catches rule breaks (plants 28 violations). |
| `tools/check_render.py` | Optional browser checks: layout, no outside requests, CSP, no-JavaScript use, consent logic. |
| `tools/make_brand_assets.py` | Redraws the favicons and share image. Only needed if the logo changes. |
| `src/` | Stylesheet, the one script, form handler, server rules, fonts, photos. |
| `CREDITS.md` | Photo and font sources. |

## Build and check

```bash
pip install pillow                 # once
python3 tools/build.py             # writes public/
python3 tools/check.py             # must print PASS
python3 tools/check.py --release   # use this before going live
```

Optional browser checks (needs Chrome or Chromium):

```bash
pip install playwright
python3 tools/check_render.py
```

## Before going live

1. Check that `PUBLISHER_NAME` and `PUBLISHER_ADDRESS` in `tools/site_config.py` match the name and address on the Google Ads account exactly (advertiser verification and payments profile). They appear in the footer of every page, on About, Contact, and in the policies.
2. Set `FIRST_PUBLISHED`, `LAST_UPDATED` and `POLICY_EFFECTIVE` to the real launch date.
3. Run `python3 tools/build.py`, then `python3 tools/check.py --release`. Both must pass.
4. Create the mailbox `contact@printassistguide.com` (the address is shown on every page and receives the contact form).
5. Deploy (next section) and send one test message through the form.

## Deploy

1. Upload everything inside `public/` to `public_html`, including the hidden file `.htaccess`.
2. The host needs **Apache** (for `.htaccess`) and **PHP 8.0 or newer** with the `mail()` function (for `contact.php`). Nothing else: no database, no Node, no Python on the server.
3. Turn on an SSL certificate for `printassistguide.com` and `www.printassistguide.com`.
4. Open `http://www.printassistguide.com/about` and confirm you land on `https://printassistguide.com/about/`.
5. Send a test message from `/contact/`. You should reach `/contact/thanks/` and the message should arrive in the mailbox. If you reach `/contact/not-sent/`, PHP `mail()` is not working on the host: ask the host to enable it or to set the sending domain.

Notes:

- `.htaccess` sends visitors to `https://printassistguide.com` in a single redirect. It is safe behind Cloudflare (it reads `X-Forwarded-Proto`), and it leaves other host names alone so that a temporary address from your host still works for testing.
- `.htaccess` has not been run on a real Apache server yet (none was available where the site was built). It uses only standard directives, but check step 4 above on the first upload. If the host answers with "500 Internal Server Error", the usual cause is a host that does not allow the `Options` line: delete line `Options -Indexes -MultiViews` and upload again.
- If the site sits behind Cloudflare, ask the host to enable "restore visitor IP" (mod_remoteip). Otherwise the form's hourly limit counts Cloudflare's address rather than each visitor's.

## Google Tag Manager

Where the ID goes: `GTM_ID` in `tools/site_config.py`, for example `GTM_ID = "GTM-ABC1234"`. Rebuild and upload. (The value ends up in `public/assets/js/site.js` on the line `var GTM_ID = '';`.) Leave it empty and the site loads no Google code at all.

What the loader does, in `src/js/site.js`:

- It loads Tag Manager only if an ID is set **and** the browser does not send Global Privacy Control **and** the visitor has not used the opt-out switch on the Privacy Policy page.
- Before the container starts, it sets consent-mode defaults: `denied` for visitors in the EEA, UK and Switzerland, `granted` elsewhere. There is no consent banner, so those visitors stay on `denied`.
- It is the only place Google code may enter the site. Do **not** paste Google's own snippets (including the `<noscript>` iframe) into the HTML: that would bypass these rules and the Privacy Policy would no longer be true.

Rules for the container:

- Use Google's built-in tag types only (Google tag, Google Ads conversion, Google Ads remarketing, Conversion Linker). The Content Security Policy blocks inline code and `eval` on purpose, so **Custom HTML tags and custom JavaScript variables will not run**.
- The Privacy Policy describes Google Ads measurement and remarketing. If you add anything else (for example Google Analytics), update section 4 of the policy in `tools/legal_text.py` first.
- No phone-call conversion tags, no chat widgets, no pop-up or exit-intent tags.

## Compliance notes

These are the Google Ads policies the site was built against (read December 2026):

- [Third-party consumer technical support](https://support.google.com/adspolicy/answer/13527027)
- [Destination experience](https://support.google.com/adspolicy/answer/16427615)
- [Unacceptable business practices](https://support.google.com/adspolicy/answer/15938071)
- [Destination requirements](https://support.google.com/adspolicy/answer/6368661)
- [EU user consent policy](https://www.google.com/about/company/user-consent-policy-help/)
- [Privacy policy requirements for remarketing](https://support.google.com/google-ads/answer/2549063)

What the build does about each:

| Risk | What the site does | Enforced by |
| --- | --- | --- |
| Reading as a support or repair service | Written guides only. No phone, chat, remote access, email help, prices or sales. Wording such as "tech support", "technician", "call us", "guaranteed" is banned outright, even in a "we do not" sentence. | `check.py` wording, phone-number and price scans |
| Implying a link with a manufacturer | Independence statement in every footer. Brand names as plain text only, never logos or brand colors. Maker names appear only on the official websites page. | `check.py` footer check; photos checked by eye |
| Hidden or unclear identity | Publisher name, address, email and "Telephone: None" on every page, About and Contact. | `check.py`; `--release` fails while details are missing |
| Fake system messages, pop-ups, redirects | No pop-ups, new windows, redirects, back-button code or alert-style elements. The floating pieces in the home hero are plain illustrations. | `check.py` script and markup scans |
| Cloaking | The same pages for every visitor and crawler. No User-Agent, referrer or location rules anywhere. | `check.py` on `.htaccess` and `site.js` |
| Hosted downloads | None. Driver links go only to the makers' official sites, from a fixed allow-list. | `check.py` link allow-list and file-type scan |
| Consent and privacy | Global Privacy Control and an on-page opt-out stop Google tags from loading. EEA, UK and Swiss visitors default to denied. Policy text is generated from the same settings as the code. | `check.py` policy checks; `check_render.py` loader tests |

Things only a person can keep true:

- **Ads must match the site.** Use guide pages or the home page as final URLs, not the official websites page. Ad text must describe free written guides. Do not use words such as "support", "helpline", "fix now" or "call", and do not use a maker's name in a way that suggests the ad is from that maker.
- **Delete contact messages within 12 months**, and never reply to them with individual printer help. The Privacy Policy and the site both promise this.
- **Keep the mailbox private.** It is the publisher's identity, not a help desk.
- **Keep guides current.** When a Windows, macOS, iOS, Android or ChromeOS menu changes, update the guide and its date.
- **Do not add** phone numbers, chat widgets, remote-access tools, prices, reviews, ratings, countdowns or downloads. `check.py` will fail if you do.

No tool can promise that Google will approve an account or an ad. Printer help is a category Google reviews closely. What this build does is remove everything those policies name.

## Editing content

- A guide: edit its entry in `tools/guides_data.py`. Keep every part (intro, "for you", "before you start", "try this first", 5 or 6 steps, "if that did not work", "when to stop", 2 to 4 questions, 3 related guides). Update `LAST_UPDATED`, or add `"updated": "YYYY-MM-DD"` to that one guide.
- A new guide: add an entry with a new `slug` and number. The home page says "20 guides" in a few places; search `tools/build.py` for "20" and update them.
- A new outside link: add its host to `ALLOWED_EXTERNAL_HOSTS` in `tools/site_config.py`, or `check.py` will reject it.
- Never edit files in `public/` by hand. They are overwritten by the next build.

## One note on the script

The original rule for these sites is one JavaScript file with two jobs: privacy choices and the Tag Manager loader. This site's file has a third, small, clearly labeled part: it lets the home-page photo follow the mouse by writing four CSS variables. It was added because the approved design asks for motion that responds to the mouse. Everything else (flip cards, filters, Windows/Mac switch, menu, FAQs, scroll effects) is HTML and CSS only and works with JavaScript off.

## Last verified

12 December 2026, on the build in this commit:

- `check.py --release`: PASS. 31 pages, 1,147 links, 35 images.
- `check_selftest.py`: PASS. All 28 planted violations caught.
- `check_render.py`: PASS at 1440x900 and 1536x800, and at phone widths 390px, 360px and 320px. No outside requests, no console or CSP errors, every section 720px or less, no sideways scroll, works with JavaScript off, opt-out and tag loader behave as the Privacy Policy says.
- Accessibility scan (axe-core, WCAG 2.1 A and AA): no violations on 31 pages. Text placed over photos cannot be measured automatically and was checked by eye.
- Contact form handler: tested on a local PHP server (redirects, honeypot, hourly limit, header-injection attempt).
- Not verified: `.htaccess` on a real Apache server, and real mail delivery. Both depend on the host.
