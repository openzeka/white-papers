/* cookie-banner.js — cookie consent (KVKK / GDPR)
 *
 * The choice is kept in localStorage (cookieConsent = accepted | rejected).
 * The Google tag is loaded only on "accepted": window.ozLoadAnalytics() in
 * _includes/head_custom.html. "Rejected" or no choice yet: no Google request.
 *
 * The footer's "Cookie preferences" button ([data-cookie-preferences],
 * _includes/footer_custom.html) deletes the stored choice and reopens the
 * banner, so an earlier Accept can be withdrawn. Withdrawing turns analytics
 * off for the rest of the page at once; Reject also deletes the Google
 * Analytics cookies already set (_ga, _ga_<id>, _gid, _gat*).
 */
(function () {
  'use strict';

  var STORAGE_KEY = 'cookieConsent';
  var banner = document.getElementById('cookie-consent-banner');
  if (!banner) return;

  var stored = null;
  try { stored = localStorage.getItem(STORAGE_KEY); } catch (e) {}

  function denyAnalytics() {
    if (typeof window.ozStopAnalytics === 'function') window.ozStopAnalytics();
  }

  // GA sets its cookies on the widest domain it can (e.g. .example.com), so
  // try the bare host and every parent domain.
  function deleteAnalyticsCookies() {
    var names = document.cookie.split(';').map(function (c) {
      return c.split('=')[0].trim();
    }).filter(function (n) {
      return /^(_ga|_ga_.+|_gid|_gat.*)$/.test(n);
    });
    if (!names.length) return;
    var parts = location.hostname.split('.');
    var domains = [''];
    for (var i = 0; i < parts.length - 1; i++) {
      domains.push('; domain=.' + parts.slice(i).join('.'));
    }
    names.forEach(function (n) {
      domains.forEach(function (d) {
        document.cookie = n + '=; Max-Age=0; path=/' + d;
      });
    });
  }

  function hideBanner() {
    banner.hidden = true;
    banner.removeAttribute('data-consent-state');
  }

  function showBanner() {
    banner.hidden = false;
    banner.setAttribute('data-consent-state', 'pending');
  }

  function setConsent(state) {
    try { localStorage.setItem(STORAGE_KEY, state); } catch (e) {}
    document.documentElement.dataset.cookieConsent = state;
    hideBanner();
    if (state === 'accepted') {
      if (typeof window.ozLoadAnalytics === 'function') {
        window.ozLoadAnalytics();
        gtag('event', 'cookie_consent', { consent_state: state });
      }
    } else {
      denyAnalytics();
      deleteAnalyticsCookies();
    }
  }

  function reopen() {
    try { localStorage.removeItem(STORAGE_KEY); } catch (e) {}
    delete document.documentElement.dataset.cookieConsent;
    denyAnalytics();
    showBanner();
    var first = banner.querySelector('[data-consent-action]');
    if (first) first.focus();
  }

  if (stored !== 'accepted' && stored !== 'rejected') showBanner();

  banner.addEventListener('click', function (e) {
    var action = e.target.getAttribute('data-consent-action');
    if (action === 'accepted' || action === 'rejected') setConsent(action);
  });

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-cookie-preferences]');
    if (!t) return;
    e.preventDefault();
    reopen();
  });
})();
