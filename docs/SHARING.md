# Sharing Vilnius views

The main page uses Cathedral Square at night. The game share button picks a nearby postcard from five illustrated areas or a city panorama. The current light selects the day or night version. These are representative camera views. The cam, time and names query parameters restore the actual view. A live link opens at the city's current time. Older links to the root continue to use the main preview.

All 13 images come from local game frames of the released city (3008f37) with locally bundled fonts. The JPEGs are only referenced from social metadata. The player never sends a screenshot, and the map does not load the JPEGs. No service is needed to generate a card on demand. A link preview may be cached by a messaging service.

The Vite build produces the default HTML and 12 nested index pages from the same template. Serve directory indexes and retain the query string. The base URL stays at the site root for assets and version checks. Preview title and image metadata are present before scripts run. The nested pages omit a common canonical URL to keep shared views distinct. The site domain belongs in game/scripts/social-pages.mjs.

## Local verification

Use the linked Tyaicoon development branch with the view controls. Follow [shared setup](SHARED-CORE.md) before publishing. The pin must be updated after the shared code is released. Use a local copy of the complete city at /generated/vilnius-tiles/. Run from game/ against the local production build with a trailing slash in the URL.

```sh
VITE_DEFAULT_SCENE=/generated/vilnius-tiles/scene.json npm run build
# Stage the local map and start the local static server before running the browser checks.
node --preserve-symlinks scripts/check-social-pages.mjs http://127.0.0.1:8959/ /tmp/vilnius-previews.jpg
node --preserve-symlinks scripts/check-view-controls.mjs http://127.0.0.1:8959/ /tmp/vilnius-controls
```

To refresh the cover set, run the following command against the local full city and rebuild. Add --reuse to typeset the existing frames again. Inspect all covers for readability and missing geometry before accepting them.

```sh
node --preserve-symlinks scripts/social-covers.mjs http://127.0.0.1:8959/ /tmp/vilnius-frames
```

On 2026-12-16 the local check verified all 13 HTML pages and 1200 × 630 images. Chrome touch emulation and mouse checks exercised the real game with test doubles for native sharing and clipboard access. The mobile check selected a building and confirmed a finished lesson stayed hidden in a new tab. Harbor and Town Hall repeated with identical scene hashes. Orchard and St Anne also built offline. The shared game suite passed 324 tests. The city suite passed 713 with 10 conditional dataset tests skipped. Physical devices and messaging apps remain unverified.
