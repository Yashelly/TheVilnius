import {prepareShare} from './view-postcards.js';
// Local labels, review route and consent UI. The reusable browser engine lives in Tyaicoon.
import {installAnalytics} from './hud/analytics.js';

export const citySettings = {
  discoveries: path => path === '/generated/vilnius-tiles/scene.json' ? import('./vilnius-secrets.js') : null,
  prepareShare,
  refreshShare(url, night) {
    if (url.pathname.startsWith('/view/')) prepareShare(url, night);
  },
  title: 'Vilnius Tycoon',
  scene: '/generated/pilot/scene.json',
  nearGround: true,
  staticAttribution: true,
  flightKey: 'vilnius-tycoon:flight',
  timetable: 'JUDU timetable',
  reference: 'Universal Lithuanian Encyclopaedia',
  language: 'Lithuanian',
  start({surveyMode}) {
    if (!surveyMode && location.origin === import.meta.env.VITE_ANALYTICS_ORIGIN && import.meta.env.VITE_GA_ID) {
      installAnalytics(import.meta.env.VITE_GA_ID);
    }
  },
  walk: [
    ['old town', 25.2870, 54.6820, 900, 8000], ['cathedral', 25.2875, 54.6858, 500, 6000],
    ['skyscrapers', 25.2790, 54.6935, 700, 8000], ['skyscrapers low', 25.2800, 54.6925, 300, 6000],
    ['green bridge', 25.2830, 54.6900, 900, 6000], ['uzupis', 25.2960, 54.6812, 900, 8000],
    ['paupys', 25.3000, 54.6772, 400, 8000], ['zoom out', 25.2975, 54.6800, 1400, 8000],
    ['wide', 25.2975, 54.6800, 2200, 8000], ['back in', 25.2975, 54.6800, 900, 6000],
    ['drag', null, null, null, 0], ['old town again', 25.2895, 54.6810, 600, 8000], ['drag', null, null, null, 0],
  ],
};
