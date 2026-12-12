/*
 * Print Assist Guide — the only script on this website.
 *
 * It does three small things and nothing else:
 *   1. Privacy choices: remembers "turn off personalized advertising".
 *   2. Tag Manager loader: loads Google Tag Manager only when it is allowed.
 *   3. Motion: lets the home-page photo follow the mouse a little.
 *
 * It never opens pop-ups, never redirects, never checks which browser you use,
 * never touches the Back button and never downloads anything.
 * Every page works with this file switched off.
 *
 * The three settings below are written by tools/build.py from tools/site_config.py.
 */
(function () {
  'use strict';

  var GTM_ID = '';                       // empty = no Google code is ever loaded
  var OPT_OUT_KEY = 'pag_ads_optout';             // the one item this site saves in the browser
  // Countries where Google's tags start with storage denied: EEA, United Kingdom, Switzerland.
  var CONSENT_DENIED_REGIONS = [
    'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE',
    'GR', 'HU', 'IE', 'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT',
    'RO', 'SK', 'SI', 'ES', 'SE', 'IS', 'LI', 'NO', 'GB', 'CH'
  ];

  /* ---------------------------------------------------------------------
   * 1. Privacy choices
   * ------------------------------------------------------------------- */

  // Global Privacy Control: a browser setting that asks sites not to sell or share data.
  var gpc = navigator.globalPrivacyControl === true;

  function optedOut() {
    try {
      return window.localStorage.getItem(OPT_OUT_KEY) === '1';
    } catch (e) {
      return false;
    }
  }

  function saveOptOut(on) {
    try {
      if (on) {
        window.localStorage.setItem(OPT_OUT_KEY, '1');
      } else {
        window.localStorage.removeItem(OPT_OUT_KEY);
      }
      return true;
    } catch (e) {
      return false; // the browser blocks storage (for example in a private window)
    }
  }

  // The switch on the Privacy Policy page. On other pages the two elements do not exist.
  function wirePrivacyChoices() {
    var status = document.getElementById('ad-status');
    var button = document.getElementById('ad-toggle');
    if (!status || !button) {
      return;
    }

    function show() {
      if (gpc) {
        status.textContent = 'Your browser sends a Global Privacy Control signal. We treat it as an opt-out, so Google’s tags do not load in this browser.';
        button.hidden = true;
        return;
      }
      button.hidden = false;
      if (optedOut()) {
        status.textContent = 'Personalized advertising is turned off in this browser. Google’s tags do not load.';
        button.textContent = 'Turn personalized advertising back on';
        button.setAttribute('aria-pressed', 'true');
      } else {
        status.textContent = 'Personalized advertising is not limited in this browser.';
        button.textContent = 'Turn off personalized advertising';
        button.setAttribute('aria-pressed', 'false');
      }
    }

    button.addEventListener('click', function () {
      var turnOff = !optedOut();
      if (!saveOptOut(turnOff)) {
        status.textContent = 'Your browser did not let us save this choice. Turn on Global Privacy Control in your browser settings instead.';
        return;
      }
      if (turnOff && window.dataLayer) {
        // Tags already running on this page are told to stop using storage at once.
        gtag('consent', 'update', {
          ad_storage: 'denied',
          ad_user_data: 'denied',
          ad_personalization: 'denied',
          analytics_storage: 'denied'
        });
      }
      show();
    });

    show();
  }

  /* ---------------------------------------------------------------------
   * 2. Tag Manager loader
   *    Loads Google Tag Manager only when ALL of these are true:
   *      - a container ID is set above,
   *      - the browser does not send Global Privacy Control,
   *      - the visitor has not turned personalized advertising off.
   * ------------------------------------------------------------------- */

  function gtag() {
    window.dataLayer.push(arguments);
  }

  function loadTagManager() {
    if (!GTM_ID || gpc || optedOut()) {
      return;
    }
    window.dataLayer = window.dataLayer || [];

    // Consent mode defaults, set before the container loads.
    // Visitors in the EEA, the UK and Switzerland start with everything denied;
    // this site shows no consent banner and never changes that to "granted".
    gtag('consent', 'default', {
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      analytics_storage: 'denied',
      region: CONSENT_DENIED_REGIONS
    });
    gtag('consent', 'default', {
      ad_storage: 'granted',
      ad_user_data: 'granted',
      ad_personalization: 'granted',
      analytics_storage: 'granted'
    });

    window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });
    var script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(GTM_ID);
    document.head.appendChild(script);
  }

  /* ---------------------------------------------------------------------
   * 3. Motion
   *    On the home page, the photo and the floating cards drift slightly
   *    with the mouse. This only writes four CSS variables; the stylesheet
   *    does the rest. Skipped on touch screens and when the visitor has
   *    asked their device to reduce motion.
   * ------------------------------------------------------------------- */

  function wireMotion() {
    var stage = document.querySelector('[data-pointer-stage]');
    if (!stage || !window.matchMedia) {
      return;
    }
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return;
    }
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      return;
    }

    var frame = 0;

    function place(mx, my, gx, gy) {
      stage.style.setProperty('--mx', mx.toFixed(3));
      stage.style.setProperty('--my', my.toFixed(3));
      stage.style.setProperty('--gx', gx.toFixed(1));
      stage.style.setProperty('--gy', gy.toFixed(1));
    }

    stage.addEventListener('pointermove', function (event) {
      if (frame) {
        return;
      }
      var box = stage.getBoundingClientRect();
      var x = (event.clientX - box.left) / box.width;
      var y = (event.clientY - box.top) / box.height;
      frame = window.requestAnimationFrame(function () {
        frame = 0;
        place(x - 0.5, y - 0.5, x * 100, y * 100);
      });
    });

    stage.addEventListener('pointerleave', function () {
      place(0, 0, 70, 40);
    });
  }

  /* --------------------------------------------------------------------- */

  loadTagManager();

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      wirePrivacyChoices();
      wireMotion();
    });
  } else {
    wirePrivacyChoices();
    wireMotion();
  }
})();
