// Offline stills. Use the actual game's opening package worker, materials, model and terrain.
// Only the lighting, art direction and camera are specific to this studio.
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {resolve, join} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {launch, parseArgs} from './lib/browser.mjs';
import {greetingFor} from '../src/intro.js';

const args = parseArgs(process.argv.slice(2));
const root = resolve(args.board);
const out = resolve(args.out);
mkdirSync(out, {recursive:true});
const board = JSON.parse(readFileSync(join(root, 'board.json')));
const base = new URL(args.url);
if (!['localhost', '127.0.0.1'].includes(base.hostname)) throw Error('Use city preview on localhost');
const sceneUrl = new URL(args.scene, base);
if (sceneUrl.origin !== base.origin) throw Error('Non-local scene');
const source = await (await fetch(sceneUrl)).json();
// Encode the opening beat directly from the 3D scene, one frame at a time.
async function recordBeat(page,size) {
  const video=spawn('ffmpeg',['-hide_banner','-loglevel','error','-y','-f','image2pipe',
    '-framerate','30','-vcodec','mjpeg','-i','pipe:0','-an','-vcodec','libx264','-preset','veryfast',
    '-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',join(out,'postcard-'+size+'.mp4')],
    {stdio:['pipe','ignore','inherit']});
  let writeError;
  video.stdin.on('error',e=>{ writeError=e; });
  const done=once(video,'close');
  try {
    for(let i=0;i<135;i++) {
      if(writeError || video.exitCode!==null) throw writeError ?? Error('Video encoder exited early');
      const frame=await page.evaluate(t=>window.openingPreview.frame(t),i/30);
      const bytes=Buffer.from(frame.split(',')[1],'base64');
      await new Promise((ok,fail)=>video.stdin.write(bytes,e=>e?fail(e):ok()));
    }
  } finally {
    video.stdin.end();
    await page.evaluate(()=>window.openingPreview.dispose());
  }
  const [code]=await done;
  if(code!==0) throw Error('Video encoder failed');
}

const {instance} = await launch();
const errors = [], frames = [];
try {
  for (const shot of board.opening.shots) {
    const page = await instance.newPage({viewport:{width:960,height:620}});
    page.on('response', r=>{ if (r.status()>=400) errors.push(r.status()+' '+r.url()); });
    page.on('pageerror', e => { errors.push(String(e)); console.error(e); });
    page.on('console', m => { if (/GL_INVALID|INVALID_VALUE|WebGL:.*error/.test(m.text())) errors.push(m.text()); if (['error','warning'].includes(m.type())) console.log(m.text().slice(0,400)); });
    if (!/^opening-[a-zA-Z0-9_-]+-[0-9a-f]{16}\.json$/.test(shot.package.file)) throw Error('Bad package file');
    const payload = readFileSync(join(root,shot.package.file));
    if (createHash('sha256').update(payload).digest('hex').slice(0,16) !== shot.package.sha256_16) throw Error('Bad package digest');
    const terrain = JSON.parse(payload).tile.terrain;
    const pack = new URL(shot.package.file,sceneUrl);
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== base.origin) { errors.push(url.href); return route.abort(); }
      if (url.pathname === sceneUrl.pathname)
        return route.fulfill({json:{...source,experience:{...source.experience,opening:board.opening}}});
      if (url.pathname === pack.pathname)
        return route.fulfill({path:join(root,shot.package.file),contentType:'application/json'});
      return route.continue();
    });
    base.search = new URLSearchParams({scene:sceneUrl.pathname, survey:'0',perf:'loop',profile:'low',
      intro:'2',introForm:'full',introHold:'1',introTitle:'1',introShot:shot.id,massing:'1',hud:'0',time:'13:00',speed:'0'});
    await page.goto(base.href);
    await page.waitForFunction(id => window.__viewer?.debug?.scene?.getObjectByName('Intro landmark '+id), shot.id,{timeout:35000});
    for (const [i,study] of board.studies.entries()) {
      if (study.shot !== shot.id) continue;
      for (const size of (args.sizes || 'wide,phone').split(',')) {
        const hour = Number(args.hour ?? ({summit:13,editorial:8,postcard:19,orbit:23})[study.style]);
        const sequence = i===0 && Boolean(args.sequence);
        const motion = Boolean(args.motion && i===0 && study.style==='postcard');
        const data = await page.evaluate(renderStill,{motion,sequence,terrain,study, lm:shot.landmark, title:board.opening.title,
          greeting:greetingFor(board.opening.greetings,hour), hour, size, datum:source.terrain?.datum_m ?? 0});
        if (motion) await recordBeat(page,size);
        const file = (i+1)+'-'+size+'.jpg';
        writeFileSync(join(out,file),Buffer.from(data.image.split(',')[1],'base64'));
        if (sequence) {
          for (const [phase, image] of Object.entries(data.alts)) {
            writeFileSync(join(out,phase+'-'+size+'.jpg'),Buffer.from(image.split(',')[1],'base64'));
          }
        }
        delete data.alts;
        delete data.image;
        frames.push({file,...data});
        console.log(file,data.greeting,data.targets);
      }
    }
    await page.close();
  }
  async function sheet(name, files, columns, width, height, numbered) {
    const gap=8, caption=numbered?32:0;
    const page=await instance.newPage({viewport:{width:width*columns+gap*(columns+1),
        height:Math.ceil(files.length/columns)*(height+gap+caption)+gap}});
    await page.setContent('<style>body{display:grid;grid-template-columns:repeat('+columns+',1fr);margin:8px;gap:8px;background:#0a101d;color:#eef3f6;font:600 16px/32px system-ui}img{display:block;width:100%}div{text-align:center}</style>'
      +files.map((f,i)=>'<div><img src="data:image/jpeg;base64,'+readFileSync(join(out,f+'.jpg')).toString('base64')+'">'+(numbered?String(i+1):'')+'</div>').join(''));
    await page.evaluate(()=>Promise.all(Array.from(document.images,img=>img.decode())));
    await page.screenshot({path:join(out,name+'.jpg'),quality:95});
    await page.close();
  }
  if (!args.sizes) {
    const ids=board.studies.map((_,i)=>i+1);
    await sheet('wide',ids.map(id=>id+'-wide'),Math.min(2,ids.length),576,360,true);
    await sheet('phone',ids.map(id=>id+'-phone'),Math.min(ids.length,4),300,550,true);
    if (args.sequence) {
      await sheet('lift',['first-wide','1-wide','lift-wide'],3,464,290,false);
      await sheet('vertical',['first-phone','1-phone','lift-phone'],3,300,550,false);
    }
  }
} finally { await instance.close(); }
writeFileSync(join(out,'frames.json'), JSON.stringify({frames,errors},null,2)+'\n');
if (errors.length || !frames.length) throw Error('Review browser failures');

async function renderStill({motion,sequence,terrain,study:s,lm,title,greeting,hour,size,datum}) {
  const {THREE:T,streaming,scene} = window.__viewer.debug;
  const phone = size === 'phone', w = phone ? 720 : 1280, h = phone ? 1320 : 800;
  const [x,z] = streaming.model.project([lm.lon,lm.lat]);
  const model = scene.getObjectByName('Intro landmark '+s.shot);
  const world = new T.Scene();
  const copy = model.clone(false);
  for (const child of model.children) {
    if (!child.userData.landmarkBatch) continue;
    const {entries,ends} = child.userData;
    entries.forEach((entry,i)=>{
      if(entry.architecture?.target !== lm.target) return;
      const part = child.clone(false);
      part.geometry = child.geometry.clone();
      const start = i ? ends[i-1] : 0;
      part.geometry.setDrawRange(start*3,(ends[i]-start)*3);
      copy.add(part);
    });
  }
  if (!copy.children.length) throw Error('Empty landmark');
  world.add(copy);
  // The game releases CPU copies after upload. Reuse its WebGL context, including texture and vertex buffers.
  const renderer = await new Promise(resolve => {
    const saved = scene.onAfterRender;
    scene.onAfterRender = function(r,...rest) {
      scene.onAfterRender = saved;
      saved.call(this,r,...rest);
      resolve(r);
    };
    window.__viewer.debug.render();
  });
  const [sky,mid,horizon,ink,accent,font,face,spacing,scale,fgWidth,fgHeight,glow] = {
    summit: ['#185e96','#78b2d8','#ffedcf','#fff9ea','#ffe683',"800 300px 'Big Shoulders Display'","italic 300px 'Snell Roundhand'",0.036,0.34,0.395,0.124,'#fff2cd'],
    editorial: ['#bd8e81','#f6ceb1','#fff1d2','#552637','#fff4d7',"300px Didot","500 300px 'Big Shoulders Display'",0.038,0.235,0.29,0.045,'#fff9b8'],
    postcard: ['#755382','#f29171','#ffe290','#ffeaaa','#ffe683',"bold 300px Futura","500 300px 'Big Shoulders Display'",0.018,0.295,0.58,0.104,'#ffd991'],
    orbit: ['#040f25','#152850','#776797','#c9deff','#ffdb95',"300 300px Unbounded","300 300px Unbounded",0.046,0.186,0.335,0.037,'#c7c9fb']
  }[s.style];
  const night = hour >= 21 || hour < 5;
  const [a,b,c] = night ? ['#02091d','#102651','#635f87'] : [sky,mid,horizon];
  const opaque = (width,height) => Object.assign(document.createElement('canvas'),{width,height}).getContext('2d');
  const g = opaque(w,h);
  const grad = g.createLinearGradient(0,0,0,h*.59);
  for(const [f,col] of [[0,a],[.61,b],[1,c]]) grad.addColorStop(f,col);
  g.fillStyle=grad; g.fillRect(0,0,w,h);
  const sunX=w*.23, sunY=h*.51;
  const halo=g.createRadialGradient(sunX,sunY,0,sunX,sunY,w*.52);
  halo.addColorStop(0,glow+(night?'32':'98')); halo.addColorStop(1,glow+'00');
  g.fillStyle=halo; g.fillRect(0,0,w,h);
  let seed=9109;
  const rand=()=>((seed=(seed*16807)%2147483647)/2147483647);
  if(night) for(let j=0;j<390;j++){
    g.fillStyle='rgba(233,239,255,'+(rand()*.65)+')';
    g.beginPath();g.arc(rand()*w,rand()*h*.49,rand()*1.25,0,Math.PI*2);g.fill();
  }
  world.background=new T.CanvasTexture(g.canvas);
  world.background.colorSpace=T.SRGBColorSpace;
  const light = new T.DirectionalLight(night ? 0xffb05b : s.style==='summit' ? 0xfff0d7 : 0xffc583,night?3.5:2.55);
  const angle=s.bearing*Math.PI/180;
  light.position.set(Math.sin(angle+1.04),night ? .23:.58,-Math.cos(angle+1.04));
  world.add(light,new T.HemisphereLight(night?0x4768a5:0xfffaff,night?0x262548:0xa38077,night ? .78:1.55));
  const camera = new T.PerspectiveCamera(42,w/h,0.5,3000);
  const flat = lm.visible_height_m < 1.35*lm.height_m;
  let dist=s.distance*lm.height_m*(phone?1.09:1);
  // Long halls need extra room on portrait screens. Fit the actual projected extremities.
  copy.updateMatrixWorld(true);
  if (flat) {
    const right = new T.Vector3(-Math.cos(angle),0,-Math.sin(angle));
    const back = new T.Vector3(Math.sin(angle),0,-Math.cos(angle));
    const limit = (.45-Math.abs(s.offset))*2*w/h*Math.tan(camera.fov*Math.PI/360);
    const v=new T.Vector3();
    for (const part of copy.children) {
      const p=part.geometry.attributes.position;
      for(let j=0;j<p.count;j++){
        v.fromBufferAttribute(p,j).applyMatrix4(part.matrixWorld);
        v.x-=x; v.z-=z;
        dist=Math.max(dist,Math.abs(v.dot(right))/limit+v.dot(back));
      }
    }
  }
  const y=lm.ground_m-datum;
  camera.position.set(x+dist*Math.sin(angle),y+Math.max(s.eye*lm.height_m,flat?dist*.082:0),z-dist*Math.cos(angle));
  camera.lookAt(x,y+s.aim*lm.height_m,z);
  camera.setViewOffset(w,h,-s.offset*w,0,w,h);
  camera.updateMatrixWorld();
  // A continuous tinted relief from the same terrain samples. The game's normal ground
  // has cutouts for roads and other layers that do not exist during the solitary opening.
  const {columns,rows,bbox:[west,south,east,north],elevations} = terrain;
  const [x0,z0] = streaming.model.project([west,north]);
  const [x1,z1] = streaming.model.project([east,south]);
  const mesh = new T.PlaneGeometry(x1-x0,z1-z0,columns-1,rows-1);
  mesh.rotateX(-Math.PI/2);
  mesh.translate((x0+x1)/2,0,(z0+z1)/2);
  elevations.forEach((v,i)=>{
    const p=mesh.attributes.position;
    const r=Math.hypot(p.getX(i)-x,p.getZ(i)-z)/lm.height_m;
    const foot=y-.7-Math.max(0,r-.38)*lm.height_m*.59;
    const ground=flat ? Math.min(v-datum,y+Math.max(0,4-r)) : v-datum;
    p.setY(i,Math.max(ground,foot));
  });
  mesh.computeVertexNormals();
  const colors = {
    summit:['#092841','#166856','#b5c35a'], editorial:['#301c35','#703747','#dd8753'],
    postcard:['#231738','#793550','#d67546'], orbit:['#02081a','#102952','#548497']
  }[s.style];
  const material = new T.ShaderMaterial({
    uniforms:{uLow:{value:new T.Color(colors[0])},uMid:{value:new T.Color(colors[1])},
      uRim:{value:new T.Color(colors[2])},uBase:{value:y},uScale:{value:Math.min(45,Math.max(14,lm.visible_height_m-lm.height_m))},
      uSun:{value:light.position.clone().normalize()},uCenter:{value:new T.Vector2(x,z)},
      uFlat:{value:flat ? dist : 0}},
    vertexShader:`varying vec3 vWorld;
      varying vec3 vNorm;
      void main(){vNorm=normal; vWorld=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`uniform vec3 uLow,uMid,uRim,uSun;
      uniform float uBase,uScale,uFlat;
      uniform vec2 uCenter;
      varying vec3 vWorld,vNorm;
      void main() {
        vec3 n=normalize(vNorm);
        float h=(vWorld.y-uBase)/uScale;
        if (uFlat>0.) h-=smoothstep(.05,.96,distance(vWorld.xz,uCenter)/uFlat);
        float light=dot(n,uSun);
        float t=clamp(1.+h+.28*(light-.5),0.,1.);
        vec3 col=mix(uLow,uMid,smoothstep(.03,1.,t));
        col=mix(col,uRim,.65*smoothstep(.76,1.13,t));
        float level=h*14.;
        float line=abs(fract(level+.5)-.5)/max(.001,fwidth(level));
        col+=uRim*.115*(1.-smoothstep(.15,.88,line))*smoothstep(-1.,-.28,h);
        gl_FragColor=vec4(col,1.);
        #include <colorspace_fragment>
      }`
  });
  const hill = new T.Mesh(mesh,material);
  // Continue the bottom tone to a level horizon beyond the edge of the samples.
  const floor = new T.Mesh(new T.PlaneGeometry(3800,3800),new T.MeshBasicMaterial({color:colors[0]}));
  floor.rotation.x=-Math.PI/2;
  floor.position.set(x,elevations.reduce((a,b)=>Math.min(a,b),Infinity)-datum-.25,z);
  world.add(hill,floor);
  const planes=[];
  async function words(text,type,fill,dy,depth,width,height,track,slant) {
    await document.fonts.load(type,text);
    const brush=opaque(2600,900);
    brush.font=type;
    brush.letterSpacing=(300*track)+'px';
    const m=brush.measureText(text);
    const tw=m.actualBoundingBoxLeft+m.actualBoundingBoxRight, th=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent;
    if (depth<dist && poster) {
      // Keep short greetings large and legible, allowing the evening line more width.
      width *= Math.max(.85,Math.min(1,tw / (th*8.6)));
    }
    brush.setTransform(2450/tw,0,0,740/th,75,80);
    brush.fillStyle=fill;
    if(depth<dist) {brush.strokeStyle=fill; brush.lineWidth=caps?1.2:1.9; brush.strokeText(text,m.actualBoundingBoxLeft,m.actualBoundingBoxAscent);}
    brush.fillText(text,m.actualBoundingBoxLeft,m.actualBoundingBoxAscent);
    const texture=new T.CanvasTexture(brush.canvas);
    texture.colorSpace=T.SRGBColorSpace;
    texture.anisotropy=8;
    const span=2*depth*Math.tan(camera.fov*Math.PI/360);
    const mesh=new T.Mesh(new T.PlaneGeometry(span*w/h*width*2600/2450,span*height*900/740),
      new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false,toneMapped:false}));
    mesh.position.set(-s.offset*span*w/h,(.5-dy)*span,-depth).applyMatrix4(camera.matrixWorld);
    mesh.quaternion.copy(camera.quaternion);
    mesh.rotateZ(slant);
    world.add(mesh);
    planes.push(mesh);
  }
  const poster=s.style==='postcard';
  const caps=['editorial','orbit','postcard'].includes(s.style);
  await words(title.toUpperCase(),font,night?'#dceaff':ink,s.title_y+(flat?(phone ? .025:-.06):0),dist*1.95,.914,scale*(phone ? .63:1),spacing,0);
  const near=dist*(flat ? .135:.24);
  const display=caps ? greeting.toUpperCase() : greeting;
  await words(display,face,accent,s.greeting_y,near,fgWidth*(phone?1.54:1),
    fgHeight*(phone ? .58:1),poster ? .13 : caps ? .22:0,caps?0:.055);
  let screenPixels;
  const target = new T.WebGLRenderTarget(w,h,{samples:4});
  target.texture.colorSpace=T.SRGBColorSpace;
  const screen=opaque(w,h);
  const frame=screen.createImageData(w,h);
  const pixels=new Uint8Array(w*h*4);
  function capture() {
    const previous = renderer.getRenderTarget();
    try {
      renderer.setRenderTarget(target);
      renderer.render(world,camera);
      renderer.readRenderTargetPixels(target,0,0,w,h,pixels);
    } finally { renderer.setRenderTarget(previous); }
    screenPixels=pixels;
    for(let j=0;j<h;j++) frame.data.set(pixels.subarray(j*w*4,(j+1)*w*4),(h-j-1)*w*4);
    screen.putImageData(frame,0,0);
    return screen.canvas.toDataURL('image/jpeg',.95);
  }
  const image = capture();
  // Reject frames where the near type is hidden by the ground or absent.
  planes[1].visible=false;
  const withType=screenPixels.slice();
  capture();
  planes[1].visible=true;
  let pixelsChanged=0;
  for(let k=0;k<screenPixels.length;k+=4)
    if (Math.abs(screenPixels[k]-withType[k])+Math.abs(screenPixels[k+1]-withType[k+1])+Math.abs(screenPixels[k+2]-withType[k+2])>45) pixelsChanged++;
  if (pixelsChanged < w*h*.0008) throw Error('Greeting is not readable on '+s.shot+' '+size);
  const eye=camera.position.clone();
  const word=planes[0].position.clone();
  const alts = {};
  if (sequence) {
    copy.visible=hill.visible=floor.visible=planes[1].visible=false;
    const start=planes[0].position.clone();
    planes[0].position.set(-s.offset*w/h*(dist*1.95)*2*Math.tan(camera.fov*Math.PI/360),0,-dist*1.95).applyMatrix4(camera.matrixWorld);
    const skyStart=world.background;
    world.background=new T.Color(s.style==='editorial'&&!night ? horizon : sky);
    alts.first=capture();
    world.background=skyStart;
    planes[0].position.copy(start);
    copy.visible=hill.visible=floor.visible=planes[1].visible=true;
    camera.position.addScaledVector(new T.Vector3(Math.sin(angle),0,-Math.cos(angle)),dist*.26);
    camera.position.y+=dist*.23;
    camera.lookAt(x,y+s.aim*lm.height_m,z);
    camera.updateMatrixWorld();
    alts.lift=capture();
  }
  function dispose() {
    target.dispose();
    world.background.dispose();
    for(const part of copy.children) part.geometry.dispose();
    mesh.dispose();material.dispose();
    floor.geometry.dispose();floor.material.dispose();
    for(const m of planes){m.material.map.dispose();m.material.dispose();m.geometry.dispose();}
    delete window.openingPreview;
  }
  if (motion) {
    const smooth=(t,start,end)=>T.MathUtils.smootherstep(t,start,end);
    const heading=new T.Vector3(Math.sin(angle),0,-Math.cos(angle));
    const offsetY=dist*1.95*2*Math.tan(camera.fov*Math.PI/360)*(.5-s.title_y);
    const top=copy.position.y;
    const down=dist*.82;
    const curtain=new T.Mesh(new T.PlaneGeometry(10,10),
      new T.MeshBasicMaterial({color:night?a:sky,transparent:true,depthWrite:false,depthTest:false}));
    // A solid field over the sky dissolves before the hill comes up.
    curtain.renderOrder=-2;
    world.add(curtain);
    const initial=camera.clone();
    initial.position.copy(eye);
    initial.lookAt(x,y+s.aim*lm.height_m,z);
    initial.updateMatrixWorld();
    curtain.position.set(0,0,-2).applyMatrix4(initial.matrixWorld);
    curtain.quaternion.copy(initial.quaternion);
    const centre=word.clone().addScaledVector(new T.Vector3(0,1,0).applyQuaternion(initial.quaternion),-offsetY);
    window.openingPreview={
      frame(t) {
        const reveal=smooth(t,.30,1.52);
        const lift=smooth(t,2.52,4.52);
        curtain.visible=t<1.10;
        curtain.material.opacity=1-smooth(t,.25,1.10);
        planes[0].position.lerpVectors(centre,word,smooth(t,.25,1.4));
        planes[0].material.opacity=1-smooth(t,3.55,4.34);
        planes[1].material.opacity=smooth(t,1.21,1.89)*(1-smooth(t,3.22,3.95));
        copy.position.y=top-down*(1-reveal);
        copy.updateMatrix();
        hill.position.y=floor.position.y=copy.position.y-top;
        floor.position.y+=elevations.reduce((a,b)=>Math.min(a,b),Infinity)-datum-.25;
        camera.position.copy(eye).addScaledVector(heading,dist*.26*lift);
        camera.position.y+=dist*.23*lift;
        camera.lookAt(x,y+s.aim*lm.height_m,z);
        camera.updateMatrixWorld();
        return capture();
      },
      dispose() {curtain.geometry.dispose();curtain.material.dispose();dispose();}
    };
  } else dispose();
  return {image,alts,pixelsChanged,study:s,greeting,hour,size,targets:[x,y,z],depths:[dist*1.95,dist,near]};
}
