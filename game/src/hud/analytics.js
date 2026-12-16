// Only the public game build configures a stream. No Google script or ping before opt-in.
const preference = 'analytics-consent-v1';

export function installAnalytics(id) {
  const toggle = document.getElementById('cookies-open');
  const panel = document.getElementById('analytics-choice');
  const disable = 'ga-disable-' + id;
  let started = false;
  function gtag() { window.dataLayer.push(arguments); }

  function start() {
    window[disable] = false;
    if (started) {
      gtag('consent', 'update', {analytics_storage: 'granted'});
      return;
    }
    started = true;
    window.dataLayer ??= [];
    window.gtag = gtag;
    gtag('consent', 'default', {
      analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied',
    });
    gtag('consent', 'update', {analytics_storage: 'granted'});
    // The stream's Google tag can send its first page_view on 'js', before 'config'.
    // Set the clean URL first so shared coordinates and query parameters stay local.
    gtag('set', {
      page_location: location.origin + location.pathname,
      page_referrer: document.referrer.split(/[?#]/)[0],
      allow_google_signals: false, allow_ad_personalization_signals: false,
      cookie_expires: 180 * 86400, cookie_update: false,
    });
    gtag('js', new Date());
    gtag('config', id);
    const tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
    document.head.append(tag);
  }

  function stop() {
    window[disable] = true;
    if (started) gtag('consent', 'update', {analytics_storage: 'denied'});
    for (const name of ['_ga', '_ga_' + id.slice(2)]) {
      for (const scope of ['', '; Domain=' + location.hostname]) {
        try { document.cookie = name + '=; Max-Age=0; Path=/' + scope; } catch {}
      }
    }
  }

  function show(open) {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  }
  function apply(choice) {
    if (choice === 'allow') start();
    else if (choice === 'decline' || started) stop();
    show(choice !== 'allow' && choice !== 'decline');
  }
  function choose(choice) {
    try { localStorage.setItem(preference, choice); } catch {}
    apply(choice);
    toggle.focus({preventScroll: true});
  }

  toggle.hidden = false;
  toggle.addEventListener('click', () => show(panel.hidden));
  document.getElementById('analytics-allow').addEventListener('click', () => choose('allow'));
  document.getElementById('analytics-decline').addEventListener('click', () => choose('decline'));
  window.addEventListener('storage', event => {
    if (event.key === preference || event.key === null) apply(event.newValue);
  });
  let saved;
  try { saved = localStorage.getItem(preference); } catch {}
  apply(saved);
}
