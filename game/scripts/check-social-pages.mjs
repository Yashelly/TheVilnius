import {launch} from './lib/browser.mjs';
import {views} from '../src/view-postcards.js';
import assert from 'node:assert/strict';

const [root,output]=process.argv.slice(2);
const {instance}=await launch();
try {
  const page=await instance.newPage({viewport:{width:1080,height:756}});
  const paths=['', ...views.flatMap(([id])=>['day','night'].map(t=>'view/'+id+'-'+t+'/'))];
  const images=[];
  for (const path of paths) {
    const response=await fetch(new URL(path,root));
    assert.equal(response.status,200);
    const html=await response.text();
    const meta=await page.evaluate(html=>{
      const doc=new DOMParser().parseFromString(html,'text/html');
      const read=name=>doc.querySelector('meta[name="'+name+'"],meta[property="'+name+'"]')?.content;
      return [doc.title,read('description'),read('og:title'),read('og:description'),read('og:image'),read('twitter:image'),read('twitter:card'),read('og:image:alt')];
    },html);
    assert.ok(meta.every(Boolean));
    const [title,description,og,body,src,twitter,card]=meta;
    assert.equal(og,title);assert.equal(description,body);assert.equal(src,twitter);
    assert.equal(card,'summary_large_image');assert.equal(new URL(src).origin,'https://thevilnius.com');
    assert.equal(new URL(src).pathname,'/social/'+(path?path.split('/')[1]:'home')+'.jpg');
    images.push(new URL(new URL(src).pathname,root).href);
  }
  assert.equal(new Set(images).size,13);
  await page.setContent('<body style="margin:0">'+images.slice(1).map(src=>'<img style="vertical-align:top" width="360" src="'+src+'">').join('')+'<img hidden src="'+images[0]+'">');
  assert.ok(await page.evaluate(()=>[...document.images].every(img=>img.naturalWidth===1200&&img.naturalHeight===630)));
  await page.screenshot({path:output,quality:92});
  console.log('Verified',images.length,'static social pages and covers');
} finally { await instance.close(); }
