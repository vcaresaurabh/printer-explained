"""Wording of the Disclaimer, Privacy Policy and Terms of Service.

Each page is a list of groups; a group is one screen-sized section holding a
few numbered clauses. A clause is (heading, [paragraphs or lists]).
A list is written as ("ul", [items]).

The same light markup as the guides applies: **bold**, [words](/path/) and
[words](https://allowed-site/). Numbers such as the retention period come
from tools/site_config.py through the `c` dictionary, so the policy always
states what the code actually does.
"""


def disclaimer(c):
    return {
        "title": "Disclaimer",
        "desc": "Print Assist Guide publishes general written printer guides. It is independent of every printer maker, and you follow the guides at your own discretion.",
        "sub": "Effective %(effective)s · Published by %(pub)s" % c,
        "glance": ("In short", "Print Assist Guide publishes general written guides. We are independent of every printer maker, we publish guides and nothing else, and you follow them at your own discretion."),
        "groups": [
            [
                ("1. Information only", ["The guides on %(domain)s give general information about setting up printers and fixing common problems. They are not tailored to your device and are not professional advice for your situation." % c]),
                ("2. Independent publisher", ["Print Assist Guide is not affiliated with, approved by, sponsored by or paid by any printer, computer or software company. Brand and product names are trademarks of their owners and are used only to say which devices a guide covers. We do not use their logos or brand colors."]),
                ("3. What we do and do not do", ["We publish written guides, and that is all. We have no phone line, no chat, no email help and no remote-access offering, and we do not repair, sell or install anything. Messages sent through our contact form are used only to improve the guides."]),
                ("4. Accuracy and differences between models", ["We check the Windows, macOS, iOS, Android and ChromeOS steps in each guide against those companies' own help pages before publishing, and we update a guide when we learn of a change. Printers, menus and software differ between models and versions, so a step may look different on your device. We cannot promise that every guide is complete, current or right for your printer."]),
            ],
            [
                ("5. Safety and warranty", ["Switch a printer off and unplug it before reaching inside. Never open sealed parts or covers that need tools. If a step would break a seal or might affect your warranty, stop and contact the manufacturer through its official website. You follow the guides at your own risk."]),
                ("6. Links to other websites", ["We link to manufacturers' official websites and to help pages from the makers of operating systems. We do not control those sites and are not responsible for their content, downloads or privacy practices. We never host drivers or software ourselves."]),
                ("7. How the site is paid for", ["The publisher pays for the site and buys ads on Google so that people can find it. We do not sell products, take payments, earn commission from links or accept money from manufacturers. See the [About page](/about/) for details."]),
                ("8. Beware of paid \"help\"", ["We never phone readers, ask for payment or ask to connect to your computer. If anyone claims to be from Print Assist Guide and does any of these, it is not us. Close the page or hang up, and contact your printer maker through its official website.", "Questions about this disclaimer can be sent through the [contact page](/contact/)."]),
            ],
        ],
    }


def terms(c):
    return {
        "title": "Terms of Service",
        "desc": "The terms for using Print Assist Guide: free written guides for personal use, followed at your own risk, from an independent publisher.",
        "sub": "Effective %(effective)s · Between you and %(pub)s" % c,
        "glance": ("In short", "Read and use the guides for free for your own needs. Do not copy them onto other sites. Follow them carefully and at your own risk."),
        "groups": [
            [
                ("1. Agreeing to these terms", ["By using %(domain)s you agree to these terms, our [Privacy Policy](/privacy-policy/) and our [Disclaimer](/disclaimer/). If you do not agree, please do not use the site." % c]),
                ("2. What the site is", ["Print Assist Guide is a free library of written guides about printers, published by %(pub)s. It is an independent publisher and is not connected to any printer maker." % c]),
                ("3. No individual help", ["We do not offer help by phone, chat, email or remote access, and we do not repair or sell anything. The contact form is only for suggesting guides and reporting errors. Sending a message does not create any service relationship."]),
                ("4. Using the guides", ["You may read, print and share links to the guides for personal, non-commercial use. You may not copy, republish or sell the text, photos or design, or present them as your own, without our written permission."]),
            ],
            [
                ("5. Your own risk", ["Guides are general and may not match your exact model. Switch off and unplug a printer before reaching inside, and never open sealed parts. If a step might damage the printer or affect your warranty, stop and contact its maker through the official website."]),
                ("6. Links to other sites", ["We link to manufacturers' and software companies' official websites. Their own terms apply there. We are not responsible for their content or downloads."]),
                ("7. No warranty", ["The site is provided \"as is\". We work to keep the guides accurate and current but make no promise that they are complete, error-free or suitable for your purpose."]),
                ("8. Limit of liability", ["To the extent the law allows, %(pub)s is not liable for any loss or damage that comes from using, or being unable to use, the site or its guides. Nothing in these terms limits rights you have that cannot be limited by law." % c]),
            ],
            [
                ("9. Trademarks", ["Brand and product names belong to their owners. We use them only to say which devices a guide covers. Their use does not mean any company endorses this site."]),
                ("10. Changes, law and contact", ["We may update these terms and will change the date at the top when we do. These terms are governed by the laws that apply where the publisher named above is established. Questions can be sent through the [contact page](/contact/) or by post to %(pub)s, %(addr)s." % c]),
            ],
        ],
    }


def privacy(c):
    return {
        "title": "Privacy Policy",
        "desc": "What Print Assist Guide collects and why: server logs, the contact form, and Google advertising tags that respect Global Privacy Control and an on-page opt-out.",
        "sub": "Effective %(effective)s · Applies to %(domain)s" % c,
        "glance": ("At a glance", "No accounts and no payments. Our own code sets no cookies. Google's advertising tags load only if a tag container is switched on for this site, your browser is not sending a Global Privacy Control signal, and you have not turned personalized advertising off below. Contact messages are emailed to us and deleted within %(months)s months." % c),
        "groups_before": [
            [
                ("1. Who is responsible", ["%(pub)s, %(addr)s, publishes this website and decides how the information described here is used. Email: %(email)s. Telephone: none." % c]),
                ("2. Server logs", ["Like every website, the server that hosts this site keeps standard logs when you visit: your IP address, your browser type, the page you asked for, the page you came from, and the date and time. Our hosting provider keeps these logs for its standard retention period to run and secure the service. We do not copy them, combine them with anything else or use them to identify visitors.", "If we place a content delivery and security network in front of the site, it processes the same technical data to deliver pages and block attacks."]),
                ("3. The contact form", ["If you use the form, we receive what you type: the topic, your message and, if you give them, your name, your email address and a guide's web address. The form sends this to our mailbox by email. We use it only to improve the guides, and delete it within %(months)s months." % c, "To limit spam, the server keeps a short-lived counter tied to a scrambled (hashed) copy of your IP address. It allows %(max_per_hour)s messages an hour. The counter expires after one hour and is deleted when the form is next used. A hidden field catches automated submissions." % c]),
            ],
            [
                ("4. Advertising: Google Tag Manager and Google Ads", [
                    "We advertise this site on Google. To measure those ads, and to show our ads to people who have visited before (remarketing), the site can load Google Tag Manager, which loads Google Ads tags.",
                    "One small script file on this site loads the tags, and only when all of these are true: a tag container is switched on for this site, your browser is not sending a Global Privacy Control signal, and you have not turned personalized advertising off in section 5. When the tags load, Google may set cookies or use similar identifiers, and receives your IP address, details of your device and browser, and the pages you view here.",
                    "Google and other third-party vendors use those cookies or identifiers to show our ads on other websites across the internet, based on your earlier visits to this site. Read [how Google uses information from sites that use its services](%(partner)s)." % c,
                    "If you visit from the European Economic Area, the United Kingdom or Switzerland, the script tells Google's tags before they start that storage for advertising and analytics is denied (Google calls this consent mode). We show no consent banner and never change that setting to granted. There, the tags do not set or read advertising cookies and your visit is not used for remarketing or ad personalization. They still load and send Google limited signals without cookies, such as the page address, your browser type and your IP address.",
                ]),
            ],
        ],
        "choices": {
            "h": "5. Your privacy choices",
            "p": [
                "If your browser sends a Global Privacy Control signal, we treat it as a request to opt out, and Google's tags never load. You can also use the switch here. Your choice is saved only in this browser, in its local storage, until you clear it or switch it back. From then on, Google's tags do not load on the pages you open in this browser.",
                "You can also manage the ads Google shows you in [Google's Ads Settings](%(ads_settings)s) and [My Ad Center](%(ad_center)s)." % c,
            ],
            "label": "Personalized advertising in this browser",
            "nojs": "This switch needs JavaScript. With JavaScript off, Google's tags cannot load on this site at all, so there is nothing to turn off.",
        },
        "groups_after": [
            [
                ("6. What is stored on your device", ["Our own code sets no cookies. If you use the switch above, one small item is saved in your browser's local storage to remember your choice. Google may set its own cookies only if its tags load, as section 4 explains. Fonts and images come from our own server, so no other company learns of your visit unless those tags load."]),
                ("7. How long we keep things", [("ul", [
                    "Server logs: our hosting provider's standard retention period",
                    "Contact messages: up to %(months)s months" % c,
                    "Spam counter tied to a hashed IP address: one hour",
                    "Your privacy choice: until you clear your browser storage or switch it back",
                ])]),
                ("8. Who receives information", ["Our hosting provider (server logs), our email provider (contact messages) and Google (only if its tags load). We may also disclose information if the law requires it.", "We do not sell personal information for money. Showing our ads through Google to people who have visited this site can count as \"sharing\" or \"targeted advertising\" under some US state privacy laws. The switch in section 5 and the Global Privacy Control signal both turn it off."]),
                ("9. What we never do", ["We have no user accounts, take no payments and ask for no passwords. We do not build profiles from contact messages, and we never use them for marketing."]),
            ],
            [
                ("10. Your rights", ["Depending on where you live, you may ask to see, correct or delete information we hold about you, or object to how we use it. Write to %(email)s or use the [contact page](/contact/). We reply within 30 days. You may also complain to your local data protection authority." % c]),
                ("11. Children", ["This site is meant for adults and is not directed at children under 13. We do not knowingly collect information from children."]),
                ("12. Security and transfers", ["The site uses HTTPS. Information is processed by us and by our providers, who may be in other countries. We use reputable providers and keep only what we need."]),
                ("13. Changes and contact", ["If we change this policy, we update the date at the top and, for important changes, say so on the home page. Questions can be sent through the [contact page](/contact/)."]),
            ],
        ],
    }
