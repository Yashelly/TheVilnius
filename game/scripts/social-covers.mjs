import {launch} from './lib/browser.mjs';
import {views} from '../src/view-postcards.js';
import {mkdirSync, readFileSync} from 'node:fs';
import {join} from 'node:path';

// Run from game/ with an approved local game preview and an output path for the camera frames.
const [base, frames] = process.argv.slice(2);
if (!frames || !base) throw Error('Usage: node --preserve-symlinks scripts/social-covers.mjs <local preview URL> <frame folder> [--reuse]');
const shots = [
 ['hill',25.29046,54.6867,382,1.10,1.12,26],
 ['old',25.2878,54.68565,452,.99,3.98,9],
 ['river',25.2796,54.69178,710,1.11,2.38,20],
 ['uzupis',25.29563,54.68166,318,.92,3.42,12],
 ['sky',25.27764,54.695,551,1.11,2.49,46],
 ['centre',25.288,54.6811,655,1.0,2.90,9]
];
const {instance}=await launch();
const viewport = {width:1200,height:630};
try {
  mkdirSync(frames,{recursive:true});
  mkdirSync('public/social',{recursive:true});
  if (!process.argv.includes('--reuse')) {
    const page=await instance.newPage({viewport,deviceScaleFactor:1,reducedMotion:'reduce'});
    await page.route('**/*',r=>r.request().url().startsWith('http') && new URL(r.request().url()).origin!==new URL(base).origin ? r.abort():r.continue());
    for (const time of ['14:20','21:30']) {
      await page.goto(base+'?hud=0&survey=0&profile=high&shots=1&perf=1&intro=0&speed=0&time='+time);
      await page.waitForFunction(()=>window.__viewer?.camera&&window.__sceneReady,null,{timeout:85000});
      await page.evaluate(()=>window.__sceneReady);
      await page.addStyleTag({content:'body * {visibility:hidden!important} #viewport canvas {visibility:visible!important}'});
      for (const v of shots) {
        await page.evaluate(async ([,lon,lat,distance,polar,azimuth,h])=>{
          const c=window.__viewer.camera, [x,z]=c.projectLonLat(lon,lat);
          await c.flyTo({target:{x,z,y:c.elevation(x,z)+h},distance,polar,azimuth},{instant:true});
          await c.settle();
        },v);
        await page.waitForTimeout(1400);
        const name=v[0]+(time==='14:20'?'-day':'-night');
        await page.screenshot({path:join(frames,name+'.png')});
      }
    }
    await page.close();
  }
  const cover=await instance.newPage({viewport,deviceScaleFactor:1});
  const font = file => 'url(data:font/woff2;base64,'+readFileSync('public/fonts/intro/'+file+'.woff2').toString('base64')+')';
  async function compose(key, label, home=false) {
    const picture='data:image/png;base64,'+readFileSync(join(frames,key+'.png')).toString('base64');
    const size = home ? 168 : Math.min(146,Math.round(1220/label.length));
    const style = `
      @font-face {font-family:Poster;src:${font('big-shoulders-display-latin-800-normal')};font-weight:800}
      @font-face {font-family:Poster;src:${font('big-shoulders-display-latin-ext-800-normal')};font-weight:800;unicode-range:U+0100-024F}
      @font-face {font-family:Track;src:${font('unbounded-latin-700-normal')};font-weight:700}
      * {margin:0} body {background:#0b152d; color:white; text-align:center}
      img {position:absolute;inset:0;filter:brightness(${key.endsWith('night')?1.26:1.12})}
      main {position:relative;height:630px;background:linear-gradient(180deg,rgba(8,16,36,.94),rgba(8,16,36,.5) 28%,transparent 55%,rgba(5,12,29,.26))}
      header {padding-top:53px;display:flex;justify-content:center;align-items:center;gap:21px;color:#ffda8b;font:700 22px/1 Track;letter-spacing:7px}
      header:before,header:after {content:"";width:85px;height:2px;background:#ffda8bb0}
      h1 {margin-top:32px;font:800 ${size}px/1 Poster;letter-spacing:-.012em;text-transform:uppercase;text-shadow:0 6px 24px #020f2566}
    `;
    await cover.setContent(`<!doctype html><meta charset="utf-8"><style>${style}</style><img src="${picture}"><main><header>${home?'LABAS VAKARAS':'VILNIUS TYCOON'}</header><h1>${home?'Vilnius':label}</h1></main>`);
    await cover.evaluate(async()=>{await document.fonts.ready;await document.querySelector('img').decode();});
    await cover.screenshot({path:'public/social/'+(home?'home':key)+'.jpg',quality:90});
  }
  await compose('old-night','Vilnius',true);
  for (const [id,label] of views) for (const time of ['day','night']) await compose(id+'-'+time,label);
} finally { await instance.close(); }
