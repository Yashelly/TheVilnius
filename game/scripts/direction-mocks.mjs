// Three visual directions for the game view's interface, as MOCKUPS over the real home view (not production code):
// each is a stylesheet and some markup injected into the running page, over the real map names. The page is loaded
// once per size and hour; every direction is then drawn, shot and removed.
//   A  Bare     no panels: type and thin line icons on the map, a soft vignette for legibility, the day as a line
//   B  Glass    small translucent blurred capsules without outlines, tinted by the sky of the hour
//   C  Sky      almost nothing: the hour is the sun on an arc across the sky, places are glowing marks, search on demand
// Usage: node game/scripts/direction-mocks.mjs --url <preview url> --fonts <dir with the fontsource packages> --out <dir>
import {mkdirSync, readFileSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '90'});
if (!opts.url || !opts.fonts || !opts.out) throw new Error('--url, --fonts and --out are required');
mkdirSync(String(opts.out), {recursive: true});

// ------------------------------------------------------------------------------------------------ fonts (mock only)
function face(family, file, {weight = '400', range = ''} = {}) {
  const data = readFileSync(file).toString('base64');
  return `@font-face{font-family:'${family}';font-weight:${weight};font-style:normal;src:url(data:font/woff2;base64,${data}) format('woff2');${range}}`;
}
const find = (pkg, name) => {
  const dir = join(String(opts.fonts), pkg, 'package', 'files');
  return join(dir, readdirSync(dir).find(f => f === name));
};
const LATIN = 'unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215;';
const EXT = 'unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+2020,U+20A0-20AB,U+20AD-20C0;';
const FONTS = [
  ...['500', '600'].flatMap(w => [
    face('Barlow SC', find('_fontsource_barlow-semi-condensed', `barlow-semi-condensed-latin-${w}-normal.woff2`), {weight: w, range: LATIN}),
    face('Barlow SC', find('_fontsource_barlow-semi-condensed', `barlow-semi-condensed-latin-ext-${w}-normal.woff2`), {weight: w, range: EXT})]),
  face('Bricolage', find('_fontsource-variable_bricolage-grotesque', 'bricolage-grotesque-latin-wght-normal.woff2'), {weight: '200 800', range: LATIN}),
  face('Bricolage', find('_fontsource-variable_bricolage-grotesque', 'bricolage-grotesque-latin-ext-wght-normal.woff2'), {weight: '200 800', range: EXT}),
  ...['300', '400'].flatMap(w => [
    face('DM Mono', find('_fontsource_dm-mono', `dm-mono-latin-${w}-normal.woff2`), {weight: w, range: LATIN}),
    face('DM Mono', find('_fontsource_dm-mono', `dm-mono-latin-ext-${w}-normal.woff2`), {weight: w, range: EXT})]),
].join('\n');

// ------------------------------------------------------------------------------------------------ the city's colours
// Sampled from the rendered home view (day and night) and lifted just enough to be read as type or light.
const CITY = {
  lamp: '#e9c88a',    // the sodium street lamps at night (rendered #dac39d at their brightest)
  roof: '#d0553a',    // the brick roofs of the old town (rendered #8d3f2d in shade, #b24a30 in sun)
  river: '#7fb0c8',   // the Neris holding the sky at dusk (rendered #2f474b in shade)
};

const icon = {
  search: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/></svg>',
  share: '<svg viewBox="0 0 24 24"><path d="M12 15V4m0 0L8 8m4-4 4 4"/><path d="M6 12v6.5A1.5 1.5 0 0 0 7.5 20h9a1.5 1.5 0 0 0 1.5-1.5V12"/></svg>',
  plus: '<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
  minus: '<svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg>',
  home: '<svg viewBox="0 0 24 24"><path d="M4 11 12 4l8 7"/><path d="M6.5 9.5V20h11V9.5"/></svg>',
  sun: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4"/></svg>',
  moon: '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/></svg>',
  needle: '<svg viewBox="0 0 24 24"><path d="M12 3 16 13H8z" class="n"/><path d="M12 21 8 11h8z" class="s"/></svg>',
  chevron: '<svg viewBox="0 0 24 24"><path d="m7 14 5-5 5 5"/></svg>',
  reset: '<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.6-5.9"/><path d="M4 4v4.2h4.2"/></svg>',
};

const baseCss = `
.hud,.map-tools,.map-bottom,.map-top,.control-goals,.status{display:none!important}
.mk{position:absolute;inset:0;z-index:6;pointer-events:none;font-synthesis:none}
.mk svg{display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
.mk *{box-sizing:border-box}
`;

// ------------------------------------------------------------------------------------------------ shared facts
function facts(page, hour) {
  return page.evaluate(() => ({
    hour: document.getElementById('time-value').textContent,
    phase: document.getElementById('time-phase').textContent,
    sun: document.getElementById('time-sun').textContent,
    open: document.getElementById('time-open').textContent,
    sky: window.__viewer.camera.hazeColor(),
    night: document.body.dataset.night === '1',
  })).then(f => {
    const [h, m] = f.hour.split(':').map(Number);
    const times = [...f.sun.matchAll(/(\d\d):(\d\d)/g)].map(x => Number(x[1]) * 60 + Number(x[2]));
    return {...f, minute: h * 60 + m, rise: times[0], set: times[1], frac: (h * 60 + m) / 1439};
  });
}
const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
const pct = (f, a = 0, b = 100) => `${(a + (b - a) * f).toFixed(2)}%`;

// The day as a gradient of the sky at that minute, from the sun's times (the real strip uses the sun model itself).
function dayGradient(f, alpha = 1) {
  const night = '#182739', dusk = '#b08c7c', day = '#dce5e9';
  const at = m => m / 1439;
  const stops = [[0, night], [at(f.rise - 70), night], [at(f.rise), dusk], [at(f.rise + 80), day], [at(f.set - 80), day],
    [at(f.set), dusk], [at(f.set + 70), night], [1, night]];
  return `linear-gradient(90deg, ${stops.map(([p, c]) => `${c} ${(p * 100).toFixed(2)}%`).join(', ')})`;
}

const PLACES = [['Vilnius Cathedral', 'Landmark'], ['Gediminas Castle Tower', 'Landmark'], ['Gate of Dawn', 'Landmark'], ['Senamiestis', 'District'], ['Žvėrynas', 'District']];
const RESULTS = [['Ged', 'imi', 'nas Castle Tower', 'Landmark'], ['Ged', 'imi', 'nas Avenue', 'Street'], ['Grand Duke Ged', 'imi', 'nas', 'Monument']];
const MOMENTS = ['Dawn', 'Noon', 'Dusk', 'Night'];

// ================================================================================================ A  Bare
// Type: Barlow Semi Condensed, the face of road and rail signage: made to be read at a glance from a moving vehicle
//   over a busy background, narrow enough for long Lithuanian street names, and at home in a transport game.
// Accent: the sodium amber of the street lamps, used only for the sun marker, the caret and what is active.
function directionA(f, {phone, open}) {
  const W = phone ? 390 : 800;
  const m = phone ? 14 : 20;
  const x = `calc(${(f.frac * 100).toFixed(2)}% )`;
  const css = `
  .A{--ink:#f4f1ea;--ink2:#cfd3d2;--accent:${CITY.lamp};font-family:'Barlow SC',sans-serif;color:var(--ink);font-weight:500;
    text-shadow:0 0 2px rgba(0,0,0,.9),0 0 6px rgba(0,0,0,.75),0 0 14px rgba(0,0,0,.5)}
  .A svg{width:${phone ? 26 : 25}px;height:${phone ? 26 : 25}px;stroke-width:1.5;filter:drop-shadow(0 0 4px rgba(4,8,10,.7))}
  .A .vig{position:absolute;inset:0;background:
    linear-gradient(rgba(5,9,12,${open ? .72 : .5}),rgba(5,9,12,0) ${open ? 300 : 150}px),
    linear-gradient(0deg,rgba(5,9,12,${open ? .78 : .62}),rgba(5,9,12,0) ${open ? 220 : 150}px),
    linear-gradient(270deg,rgba(5,9,12,.4),rgba(5,9,12,0) 90px),radial-gradient(ellipse at 50% 46%,rgba(5,9,12,0) 52%,rgba(5,9,12,.34) 100%)}
  .A .search{position:absolute;left:${m}px;top:${m - 2}px;display:flex;align-items:center;gap:12px;font-size:${phone ? 20 : 19}px;letter-spacing:.01em}
  .A .search .line{position:absolute;left:0;right:0;bottom:-8px;height:1px;background:linear-gradient(90deg,var(--ink),rgba(244,241,234,.0))}
  .A .search .q{min-width:${phone ? 230 : 300}px}.A .search .caret{display:inline-block;width:1.5px;height:20px;background:var(--accent);margin-left:2px;vertical-align:-4px}
  .A .res{position:absolute;left:${m + 34}px;top:${m + 34}px;margin:0;padding:0;list-style:none;font-size:${phone ? 22 : 21}px;font-weight:500;line-height:1.55}
  .A .res b{font-weight:600;color:var(--accent)}.A .res small{display:block;margin:-4px 0 6px;font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--ink2);font-weight:500}
  .A .share{position:absolute;right:${m}px;top:${m - 2}px}
  .A .tools{position:absolute;right:${m - 2}px;top:50%;transform:translateY(-50%);display:grid;gap:${phone ? 22 : 18}px;justify-items:center}
  .A .tools svg.needle{width:30px;height:30px}.A .tools .n{fill:var(--ink);stroke:none}.A .tools .s{fill:rgba(244,241,234,.38);stroke:none}.A .tools svg.needle{width:26px;height:26px}
  .A .tools .nl{font-size:11px;letter-spacing:.2em;margin-top:-16px;color:var(--ink2)}
  .A .time{position:absolute;left:${m}px;right:${m}px;bottom:${phone ? 38 : 26}px;height:${open ? 74 : 40}px}
  .A .time .line{position:absolute;left:0;right:0;bottom:${open ? 30 : 6}px;height:${open ? 3 : 2}px;border-radius:2px;background:${dayGradient(f)};box-shadow:0 0 8px rgba(0,0,0,.5)}
  .A .time .mark{position:absolute;bottom:${open ? 24 : 0}px;left:${x};width:${open ? 15 : 11}px;height:${open ? 15 : 11}px;margin-left:-${open ? 7.5 : 5.5}px;border-radius:50%;
    background:var(--accent);box-shadow:0 0 0 ${open ? 6 : 4}px rgba(233,200,138,.22),0 0 18px rgba(233,200,138,.85)}
  .A .time .hour{position:absolute;bottom:${open ? 46 : 20}px;left:${x};transform:translateX(${f.frac > .8 ? '-100%' : f.frac < .12 ? '0' : '-50%'});white-space:nowrap;font-size:${phone ? 18 : 17}px;letter-spacing:.02em}
  .A .time .hour b{font-weight:600;font-size:${open ? 26 : 19}px;font-variant-numeric:tabular-nums;margin-right:8px}.A .time .hour span{color:var(--ink2);font-weight:500}
  .A .time .ticks{position:absolute;left:0;right:0;bottom:6px;display:${open ? 'flex' : 'none'};justify-content:space-between;font-size:12px;color:var(--ink2);letter-spacing:.12em;font-variant-numeric:tabular-nums}
  .A .time .moments{position:absolute;right:0;top:-34px;display:${open ? 'flex' : 'none'};gap:${phone ? 16 : 22}px;font-size:${phone ? 16 : 16}px;letter-spacing:.14em;text-transform:uppercase}
  .A .time .moments i{font-style:normal}.A .time .reset{position:absolute;left:0;top:${phone ? -64 : -30}px;display:${open ? 'flex' : 'none'};gap:8px;align-items:center;font-size:15px;color:var(--ink2)}
  .A .time .reset svg{width:17px;height:17px}.A .time .reset b{color:var(--ink);font-weight:600}
  .map-label{font-family:'Barlow SC',sans-serif!important;color:#f4f1ea!important;text-shadow:0 0 2px rgba(0,0,0,.95),0 0 6px rgba(0,0,0,.85),0 0 14px rgba(0,0,0,.6)!important;${open ? 'opacity:.14!important;' : ''}}
  .map-label[data-kind=street]{font-size:11.5px!important;font-weight:600!important;letter-spacing:.14em!important;color:#e7e3da!important}
  .map-label[data-kind=landmark]{font-size:15.5px!important;font-weight:600!important;letter-spacing:.02em!important}
  .map-label[data-kind=landmark]::before{border:0!important;background:${CITY.lamp}!important;box-shadow:0 0 0 3px rgba(233,200,138,.25),0 0 10px rgba(233,200,138,.8)!important;width:6px!important;height:6px!important;margin-top:-3px!important}
  .district-label{font-family:'Barlow SC',sans-serif!important;font-weight:500!important;letter-spacing:.34em!important;color:#f4f1ea!important;text-shadow:0 0 4px rgba(4,8,10,.9),0 0 12px rgba(4,8,10,.7)!important}`;
  const html = `<div class="mk A"><div class="vig"></div>
  <div class="search">${icon.search}${open ? `<span class="q">gedim<i class="caret"></i></span><i class="line"></i>` : ''}</div>
  ${open ? `<ul class="res">${RESULTS.map(([a, b, c, k]) => `<li>${a}<b>${b}</b>${c}<small>${k}</small></li>`).join('')}</ul>` : ''}
  <div class="share">${icon.share}</div>
  <div class="tools"><div>${icon.needle}</div>${icon.plus}${icon.minus}${icon.home}</div>
  <div class="time"><div class="reset">${icon.reset}<span>Opening hour <b>${f.open}</b></span></div>
    <div class="moments">${MOMENTS.map(t => `<i>${t}</i>`).join('')}</div>
    <div class="hour"><b>${f.hour}</b><span>${f.phase}</span></div><div class="line"></div><div class="mark"></div>
    <div class="ticks"><i>00</i><i>06</i><i>12</i><i>18</i><i>24</i></div></div></div>`;
  return {css, html};
}

// ================================================================================================ B  Glass
// Type: Bricolage Grotesque, a grotesque with a slightly odd, drawn-by-hand width and tight joins: it has a voice
//   (not a UI default), holds up at 13 px on blur, and its numerals stay even for the clock.
// Accent: the red of the old-town roofs, for the sun, the thumb and the active word; the glass itself takes the sky.
function directionB(f, {phone, open}) {
  const sky = hex(f.sky), glass = mix(sky, [6, 9, 12], 0.8), lift = mix(sky, [255, 255, 255], 0.0);
  const bg = `rgba(${glass.join(',')},.5)`, bgOpen = `rgba(${glass.join(',')},.62)`;
  const m = phone ? 10 : 16;
  const css = `
  .B{--accent:${CITY.roof};--ink:#f3f1ec;--ink2:rgba(243,241,236,.66);font-family:'Bricolage',sans-serif;color:var(--ink);font-weight:450;font-variation-settings:'wdth' 92}
  .B svg{width:20px;height:20px;stroke-width:1.5;flex:none}
  .B .cap{background:${bg};backdrop-filter:blur(18px) saturate(1.25);-webkit-backdrop-filter:blur(18px) saturate(1.25);border-radius:999px}
  .B .search{position:absolute;left:${m}px;top:${m}px;height:42px;display:flex;align-items:center;gap:10px;padding:0 16px 0 13px;font-size:15px;
    ${open ? `width:${phone ? 'calc(100% - 76px)' : '330px'}` : ''}}
  .B .search .q{flex:1}.B .search .caret{display:inline-block;width:1.5px;height:17px;background:var(--accent);vertical-align:-3px;margin-left:1px}
  .B .search .ph{color:var(--ink2)}
  .B .res{position:absolute;left:${m}px;top:${m + 50}px;width:${phone ? 'calc(100% - 76px)' : '330px'};padding:8px 6px;border-radius:22px;background:${bgOpen};backdrop-filter:blur(22px) saturate(1.3);-webkit-backdrop-filter:blur(22px) saturate(1.3)}
  .B .res div{padding:9px 14px;border-radius:14px;font-size:16.5px;font-weight:500;display:flex;justify-content:space-between;align-items:baseline;gap:12px}
  .B .res div:first-child{background:rgba(255,255,255,.1)}.B .res b{color:#ff8b72;font-weight:650}.B .res small{font-size:12px;color:var(--ink2);letter-spacing:.04em}
  .B .share{position:absolute;right:${m}px;top:${m}px;width:42px;height:42px;display:grid;place-items:center}
  .B .tools{position:absolute;right:${m}px;top:50%;transform:translateY(-50%);width:42px;padding:6px 0;border-radius:21px;display:grid;gap:2px;justify-items:center}
  .B .tools > *{width:42px;height:38px;display:grid;place-items:center}.B .tools svg{width:19px;height:19px}.B .tools .n{fill:var(--ink);stroke:none}.B .tools .s{fill:var(--accent);stroke:none}
  .B .time{position:absolute;left:50%;transform:translateX(-50%);bottom:${phone ? 34 : 28}px;display:flex;flex-direction:column;gap:${open ? 14 : 0}px;width:${open ? (phone ? 'calc(100% - 20px)' : '480px') : 'auto'};
    padding:${open ? '14px 18px 14px' : '0 16px 0 12px'};height:${open ? 'auto' : '42px'};border-radius:${open ? '26px' : '999px'};background:${open ? bgOpen : bg};
    backdrop-filter:blur(20px) saturate(1.3);-webkit-backdrop-filter:blur(20px) saturate(1.3)}
  .B .time .row{display:flex;align-items:center;gap:10px;height:${open ? 'auto' : '42px'}}
  .B .time .row svg{color:var(--accent);stroke:#ff8b72}
  .B .time .hr{font-size:${open ? 26 : 17}px;font-weight:620;font-variant-numeric:tabular-nums;letter-spacing:-.01em}.B .time .ph{color:var(--ink2);font-size:15px}
  .B .time .chev{margin-left:auto}.B .time .chev svg{stroke:var(--ink2);width:18px;height:18px}
  .B .time .trk{position:relative;height:8px;border-radius:4px;background:${dayGradient(f)};display:${open ? 'block' : 'none'}}
  .B .time .thumb{position:absolute;left:${(f.frac * 100).toFixed(2)}%;top:50%;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 5px rgba(208,85,58,.3),0 2px 8px rgba(0,0,0,.45)}
  .B .time .foot{display:${open ? 'flex' : 'none'};justify-content:space-between;align-items:center;font-size:14px;color:var(--ink2)}
  .B .time .foot span:last-child{display:flex;gap:${phone ? 14 : 18}px;color:var(--ink);font-weight:520}
  .map-label{font-family:'Bricolage',sans-serif!important;color:#f6f4ef!important;text-shadow:0 1px 2px rgba(5,8,10,.8),0 0 10px rgba(5,8,10,.6)!important}
  .map-label[data-kind=street]{font-size:11px!important;font-weight:560!important;letter-spacing:.1em!important;color:#e3e1da!important;text-transform:uppercase}
  .map-label[data-kind=landmark]{font-size:14.5px!important;font-weight:620!important;letter-spacing:-.005em!important}
  .map-label[data-kind=landmark]::before{border:0!important;background:${CITY.roof}!important;box-shadow:0 0 0 2.5px rgba(255,255,255,.55)!important;width:7px!important;height:7px!important;margin-top:-3.5px!important}
  .district-label{font-family:'Bricolage',sans-serif!important;font-weight:600!important;letter-spacing:.3em!important;color:#f6f4ef!important;text-shadow:0 1px 3px rgba(5,8,10,.85),0 0 14px rgba(5,8,10,.6)!important}`;
  const html = `<div class="mk B">
  <div class="search cap">${icon.search}${open ? `<span class="q">gedim<i class="caret"></i></span>` : ''}</div>
  ${open ? `<div class="res">${RESULTS.map(([a, b, c, k]) => `<div><span>${a}<b>${b}</b>${c}</span><small>${k}</small></div>`).join('')}</div>` : ''}
  <div class="share cap">${icon.share}</div>
  <div class="tools cap"><div>${icon.needle}</div><div>${icon.plus}</div><div>${icon.minus}</div><div>${icon.home}</div></div>
  <div class="time"><div class="row">${f.night ? icon.moon : icon.sun}<span class="hr">${f.hour}</span><span class="ph">${f.phase}</span><span class="chev">${icon.chevron}</span></div>
    <div class="trk"><div class="thumb"></div></div>
    <div class="foot"><span>${f.sun.replace('Sunrise', '↑').replace('Sunset', '↓')}</span><span>${MOMENTS.map(t => `<i style="font-style:normal">${t}</i>`).join('')}</span></div></div></div>`;
  return {css, html};
}

// ================================================================================================ C  Sky
// Type: DM Mono Light, lowercase, wide-tracked: the voice of an instrument or a survey sheet, so names sit on the
//   city like annotations and the numerals of the clock need no tabular trick. One family, three sizes.
// Accent: the river holding the sky, a pale steel blue, for the glow of places and the arc; the sun keeps its own colour.
function directionC(f, {phone, open}) {
  const W = phone ? 390 : 800, m = phone ? 18 : 26;
  const x0 = m, x1 = W - m, cx = x0 + f.frac * (x1 - x0);
  const amp = phone ? 34 : 44, base = phone ? 78 : 74;
  const yAt = t => base - amp * Math.cos(2 * Math.PI * (t * 1439 - 730) / 1440);
  const path = Array.from({length: 49}, (_, i) => { const t = i / 48; return `${i ? 'L' : 'M'}${(x0 + t * (x1 - x0)).toFixed(1)},${yAt(t).toFixed(1)}`; }).join('');
  const sunY = yAt(f.frac);
  const night = f.night;
  const mark = t => { const tt = t / 1439; return `<text x="${(x0 + tt * (x1 - x0)).toFixed(1)}" y="${(yAt(tt) - 16).toFixed(1)}" text-anchor="middle">`; };
  const css = `
  .C{--accent:${CITY.river};--ink:#eef0ef;font-family:'DM Mono',monospace;font-weight:300;color:var(--ink);text-shadow:0 0 4px rgba(3,7,10,.8),0 0 12px rgba(3,7,10,.55)}
  .C .arc{position:absolute;left:0;top:0;width:100%;height:${phone ? 140 : 150}px;overflow:visible}
  .C .arc path.track{fill:none;stroke:rgba(238,240,239,${open ? .7 : .34});stroke-width:${open ? 1.4 : 1};${open ? '' : 'stroke-dasharray:1 5;'}}
  .C .arc text{font:300 11.5px 'DM Mono';letter-spacing:.14em;fill:rgba(238,240,239,.85);text-transform:lowercase}
  .C .sun{position:absolute;left:${cx.toFixed(1)}px;top:${sunY.toFixed(1)}px;width:${open ? 34 : 16}px;height:${open ? 34 : 16}px;margin:-${open ? 17 : 8}px 0 0 -${open ? 17 : 8}px;border-radius:50%;
    background:${night ? 'radial-gradient(circle at 35% 35%,#fbfaf2,#c9ccd0)' : 'radial-gradient(circle,#fff6d6,#ffd98a)'};
    box-shadow:0 0 ${open ? 30 : 16}px ${open ? 10 : 4}px ${night ? 'rgba(200,214,235,.5)' : 'rgba(255,214,130,.7)'}}
  .C .hour{position:absolute;top:${(sunY + (open ? 30 : 16)).toFixed(1)}px;left:${cx.toFixed(1)}px;transform:translateX(${f.frac > .85 ? '-100%' : f.frac < .1 ? '0' : '-50%'});font-size:${open ? 34 : 14}px;letter-spacing:${open ? '.04em' : '.12em'};white-space:nowrap}
  .C .hour small{display:${open ? 'block' : 'none'};font-size:12px;letter-spacing:.2em;text-align:center;margin-top:2px;color:rgba(238,240,239,.8)}
  .C .reset{position:absolute;left:${m}px;top:${base + (open ? 70 : 0) + 0}px;display:${open ? 'block' : 'none'};font-size:12px;letter-spacing:.14em}
  .C .n{position:absolute;right:${m}px;top:${phone ? 150 : 160}px;font-size:11px;letter-spacing:.2em;display:grid;gap:14px;justify-items:center;color:rgba(238,240,239,.8)}
  .C .n i{font-style:normal;display:block;width:1px;height:18px;background:linear-gradient(var(--ink),rgba(238,240,239,.2))}
  .C .zoom{position:absolute;right:${m - 2}px;bottom:${phone ? 38 : 28}px;display:grid;gap:4px;font-size:20px;line-height:1;text-align:center;color:rgba(238,240,239,.75);font-weight:300}
  .C .hint{position:absolute;left:${m}px;bottom:${phone ? 40 : 30}px;font-size:12px;letter-spacing:.18em;color:rgba(238,240,239,.62)}
  .C .scrim{position:absolute;inset:0;background:${open ? 'radial-gradient(ellipse at 50% 46%,rgba(4,8,10,.78),rgba(4,8,10,.3) 75%)' : 'none'}}
  .C .find{position:absolute;left:50%;top:${phone ? 250 : 215}px;transform:translateX(-50%);width:${phone ? 320 : 380}px;display:${open ? 'block' : 'none'}}
  .C .find .in{font-size:${phone ? 22 : 24}px;letter-spacing:.04em;padding-bottom:10px;border-bottom:1px solid rgba(238,240,239,.55)}
  .C .find .in i{display:inline-block;width:1.5px;height:24px;background:var(--accent);vertical-align:-4px;margin-left:2px}
  .C .find ul{margin:14px 0 0;padding:0;list-style:none;font-size:${phone ? 16 : 17}px;line-height:2}
  .C .find li b{font-weight:400;color:var(--accent)}.C .find li small{float:right;font-size:11px;letter-spacing:.18em;color:rgba(238,240,239,.65);text-transform:lowercase}
  .map-label{${open ? 'opacity:.1!important;' : ''}font-family:'DM Mono',monospace!important;font-weight:300!important;color:#eef0ef!important;text-shadow:0 0 4px rgba(3,7,10,.9),0 0 12px rgba(3,7,10,.6)!important;text-transform:lowercase!important}
  .map-label[data-kind=street]{font-size:10px!important;letter-spacing:.2em!important;opacity:.62!important;font-weight:300!important}
  .map-label[data-kind=landmark]{font-size:0!important;padding-left:0!important}
  .map-label[data-kind=landmark][data-featured="1"]{font-size:11.5px!important;letter-spacing:.1em!important;padding-left:0!important;padding-top:14px!important}
  .map-label[data-kind=landmark]::before{left:50%!important;top:auto!important;bottom:0!important;margin:0 0 -4px -4px!important;width:8px!important;height:8px!important;border:0!important;
    background:${CITY.river}!important;box-shadow:0 0 0 4px rgba(127,176,200,.2),0 0 16px 5px rgba(127,176,200,.8)!important;text-shadow:none}
  .map-label[data-kind=landmark][data-featured="1"]::before{top:0!important;bottom:auto!important;margin:0 0 0 -4px!important}
  .district-label{font-family:'DM Mono',monospace!important;font-weight:300!important;font-size:12px!important;letter-spacing:.5em!important;text-transform:lowercase!important;color:rgba(238,240,239,.9)!important;text-shadow:0 0 4px rgba(3,7,10,.85),0 0 14px rgba(3,7,10,.6)!important}`;
  const moments = open ? [['dawn', f.rise], ['noon', 730], ['dusk', f.set], ['night', Math.min(1380, f.set + 120)]].map(([t, mm]) => `${mark(mm)}${t}</text>`).join('') : '';
  const html = `<div class="mk C"><div class="scrim"></div>
  <svg class="arc" viewBox="0 0 ${W} 150"><path class="track" d="${path}"/>${moments}</svg>
  <div class="sun"></div><div class="hour">${f.hour}<small>${f.phase.toLowerCase()}</small></div>
  <div class="reset">↺ opening hour ${f.open}</div>
  <div class="n"><span>n</span><i></i></div>
  <div class="zoom"><span>+</span><span>−</span></div>
  <div class="hint">${open ? '' : phone ? '' : '/ search'}</div>
  <div class="find"><div class="in">gedim<i></i></div><ul>${RESULTS.map(([a, b, c, k]) => `<li>${a}<b>${b}</b>${c}<small>${k}</small></li>`).join('')}</ul></div></div>`;
  return {css, html};
}

const DIRECTIONS = {A: directionA, B: directionB, C: directionC};
const SIZES = {'800x600': {width: 800, height: 600, phone: false}, phone: {width: 390, height: 844, phone: true}};
const HOURS = {day: '14:05', dusk: '15:50', night: '21:30'};

const {instance} = await launch(opts);
for (const [sizeName, size] of Object.entries(SIZES)) {
  for (const [hourName, time] of Object.entries(HOURS)) {
    let page, context;
    for (let attempt = 1; ; attempt++) {
      context = await instance.newContext({viewport: {width: size.width, height: size.height}, hasTouch: size.phone, isMobile: size.phone, deviceScaleFactor: size.phone ? 2 : 1});
      page = await context.newPage();
      try {
        await page.addInitScript(() => { try { localStorage.clear(); sessionStorage.clear(); } catch {} });
        await page.goto(withParams(String(opts.url), {survey: '0', time}), {waitUntil: 'load'});
        await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
        await page.evaluate(() => window.__sceneReady);
        await page.evaluate(() => window.__viewer.camera.settle());
        break;
      } catch (error) { await context.close(); if (attempt >= 3) throw error; }
    }
    await page.addStyleTag({content: FONTS + baseCss});
    await page.evaluate(() => document.fonts.ready);
    const f = await facts(page, time);
    for (const [name, build] of Object.entries(DIRECTIONS)) {
      for (const open of [false, true]) {
        const {css, html} = build(f, {phone: size.phone, open});
        const handle = await page.addStyleTag({content: css});
        await page.evaluate(markup => { document.getElementById('map').insertAdjacentHTML('beforeend', markup); }, html);
        await page.evaluate(() => document.fonts.ready);
        await page.waitForTimeout(450);
        await page.screenshot({path: join(String(opts.out), `${name}-${sizeName}-${hourName}-${open ? 'open' : 'closed'}.png`)});
        await page.evaluate(() => document.querySelector('.mk')?.remove());
        await handle.evaluate(node => node.remove());
      }
    }
    process.stderr.write(`shot ${sizeName} ${hourName}\n`);
    await context.close();
  }
}
await instance.close();
