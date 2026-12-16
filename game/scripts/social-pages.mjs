import {existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {views} from '../src/view-postcards.js';

const origin = 'https://thevilnius.com';
const escape = s => s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');

function tags(title, description, image, alt, home = false) {
  const cover = origin + '/social/' + image + '.jpg';
  const fields = {
    description,
    'og:type':'website', 'og:site_name':'Vilnius Tycoon', 'og:title':title, 'og:description':description,
    'og:image':cover, 'og:image:type':'image/jpeg', 'og:image:width':'1200', 'og:image:height':'630', 'og:image:alt':alt,
    'twitter:card':'summary_large_image', 'twitter:title':title, 'twitter:description':description,
    'twitter:image':cover, 'twitter:image:alt':alt,
    // Preserve the full fetched URL for shared cameras. A common canonical URL would collapse distinct views.
    ...(home ? {'og:url':origin+'/'} : {robots:'noindex,follow'}),
  };
  return ['<title>'+escape(title)+'</title>', ...Object.entries(fields).map(([name,value]) =>
    '<meta '+(name.startsWith('og:')?'property':'name')+'="'+name+'" content="'+escape(value)+'">')].join('\n    ');
}

// Static, crawler-readable pages. Only the HTML head differs and all routes reuse the same game assets.
export function socialPages() {
  return {
    name: 'city-social-pages',
    apply: 'build',
    writeBundle({dir}) {
      const root = join(dir,'index.html');
      const html = readFileSync(root,'utf8');
      if (!/<title>[^<]*<\/title>/.test(html)) throw Error('Missing game title');
      function write(folder,title,description,image,alt) {
        if (!existsSync(join(dir,'social',image+'.jpg'))) throw Error('Missing social cover '+image);
        const page = html.replace(/<title>[^<]*<\/title>/, () => tags(title, description, image, alt, !folder));
        mkdirSync(join(dir,folder), {recursive:true});
        writeFileSync(join(dir,folder,'index.html'),page);
      }
      write('', 'Vilnius Tycoon · Explore Vilnius in 3D',
        'From the rooftops of the Old Town to the last trolleybus home. Explore Vilnius in 3D, follow a ride and watch the city light up at dusk.',
        'home', 'Cathedral Square and the lights of Vilnius seen from above at night.');
      for (const [id,label,,,,story] of views) {
        for (const time of ['day','night']) {
          const key = id+'-'+time;
          write('view/'+key, label+' · A view from Vilnius Tycoon', 'Open this shared view in 3D. '+story,
            key, label+' in Vilnius Tycoon, seen from above '+(time==='day'?'by day.':'at night.'));
        }
      }
    },
  };
}
