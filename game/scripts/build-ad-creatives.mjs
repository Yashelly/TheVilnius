// Pass the local catalogue to the shared poster renderer.
import {fileURLToPath} from 'node:url';

const path = relative => fileURLToPath(new URL(relative, import.meta.url));
if (!process.argv.includes('--config')) process.argv.push('--config', path('../../configs/vilnius-ad-creatives.json'));
if (!process.argv.includes('--output')) process.argv.push('--output', path('../public/ad-creatives'));
await import('./render-posters.mjs');
