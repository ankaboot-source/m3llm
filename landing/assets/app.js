/* ===== m3llm Welcome Page — app.js ===== */

(function () {
  'use strict';

  /* --- 1. i18n: language toggle --- */
  var LANG_KEY = 'm3llm_lang';

  function getLang() {
    var stored = localStorage.getItem(LANG_KEY);
    if (stored) return stored;
    return (navigator.language || '').startsWith('ar') ? 'ar' : 'fr';
  }

  function applyLang(lang) {
    var html = document.documentElement;
    html.lang = lang;
    html.dir = lang === 'ar' ? 'rtl' : 'ltr';

    var els = document.querySelectorAll('[data-fr][data-ar]');
    els.forEach(function (el) {
      var text = el.getAttribute('data-' + lang);
      if (text) el.textContent = text;
      // Update placeholder for input elements
      if (el.tagName === 'INPUT' && el.hasAttribute('placeholder')) {
        el.setAttribute('placeholder', text || el.getAttribute('data-' + lang));
      }
    });

    // Update lang toggle button label (shows the OTHER language)
    var toggles = document.querySelectorAll('#lang-toggle, #footer-lang-toggle');
    toggles.forEach(function (btn) {
      btn.textContent = lang === 'fr' ? 'ع' : 'FR';
    });

    localStorage.setItem(LANG_KEY, lang);
  }

  function toggleLang() {
    var current = getLang();
    applyLang(current === 'fr' ? 'ar' : 'fr');
  }

  /* --- 2. Redirect logic (delegated click + Enter on input) --- */
  function redirectTo(e) {
    var target = e.currentTarget;
    var url = target.getAttribute('data-redirect');
    if (url) {
      e.preventDefault();
      window.location.href = url;
    }
  }

  function setupRedirects() {
    // All elements with data-redirect
    var redirectEls = document.querySelectorAll('[data-redirect]');
    redirectEls.forEach(function (el) {
      el.addEventListener('click', redirectTo);
    });

    // Enter key on hero input
    var heroInput = document.getElementById('hero-input');
    if (heroInput) {
      heroInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var url = heroInput.getAttribute('data-redirect');
          if (url) window.location.href = url;
        }
      });
    }
  }

  /* --- 3. Welcome cookie (tells Caddy the user has seen the welcome page) --- */
  function setWelcomeCookie() {
    document.cookie = 'm3llm_welcome=1; max-age=31536000; path=/; SameSite=Lax';
  }

  /* --- 4. Cookie consent banner --- */
  var COOKIE_OK_KEY = 'm3llm_cookie_ok';

  function setupCookieBanner() {
    var banner = document.getElementById('cookie-banner');
    var acceptBtn = document.getElementById('cookie-accept');
    if (!banner || !acceptBtn) return;

    if (localStorage.getItem(COOKIE_OK_KEY)) {
      banner.hidden = true;
      return;
    }

    banner.hidden = false;
    acceptBtn.addEventListener('click', function () {
      localStorage.setItem(COOKIE_OK_KEY, '1');
      banner.hidden = true;
    });
  }

  /* --- 5. Fade-and-rise entrance (IntersectionObserver) --- */
  function setupReveal() {
    var reveals = document.querySelectorAll('.reveal');
    if (!reveals.length) return;

    // Stagger delay per section
    var delay = 0;
    reveals.forEach(function (el) {
      el.style.transitionDelay = delay + 's';
      delay += 0.1;
    });

    if (!('IntersectionObserver' in window)) {
      // Fallback: show everything immediately
      reveals.forEach(function (el) { el.classList.add('visible'); });
      return;
    }

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target); // once-only
        }
      });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

    reveals.forEach(function (el) { observer.observe(el); });
  }

  /* --- 6. Theme detection (system preference only, v1) --- */
  function setupTheme() {
    // CSS handles dark mode via @media (prefers-color-scheme: dark).
    // No JS needed for v1 — the media query does it all.
    // This function is a placeholder for v2 manual toggle.
  }

  /* --- Init --- */
  function init() {
    applyLang(getLang());

    var langToggle = document.getElementById('lang-toggle');
    if (langToggle) langToggle.addEventListener('click', toggleLang);

    var footerLangToggle = document.getElementById('footer-lang-toggle');
    if (footerLangToggle) footerLangToggle.addEventListener('click', toggleLang);

    setupRedirects();
    setWelcomeCookie();
    setupCookieBanner();
    setupReveal();
    setupTheme();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
