// Encode small, uncropped previews before bundling each mobile section.
import sharp from 'sharp';
import {readFileSync,existsSync,mkdirSync} from 'node:fs';
const dir='_mobile_thumbs/';
mkdirSync(dir,{recursive:true});
const art=JSON.parse(readFileSync('docs/applications.json','utf8')).items;
const files=new Set(['figures/cover.jpg']);
for(const x of art)for(const p of [x.picture,x.extraPicture]){
 if(/^figures\/[a-z0-9-]+\.jpg$/.test(p?.preview))files.add(p.preview);
}
const list=[...files];
async function make(name){
 if(!existsSync('docs/'+name))return;
 const ill=name.startsWith('figures/art-'),cover=name==='figures/cover.jpg';
 const im=sharp('docs/'+name);
 const width=ill?312:cover?580:560;
 await im.resize({width,height:cover?320:520,fit:'inside',withoutEnlargement:true}).jpeg({quality:ill?70:76,mozjpeg:true}).toFile(dir+name.slice(8));
}
for(let i=0;i<list.length;i+=6)await Promise.all(list.slice(i,i+6).map(make));
console.log('Mobile photos',list.length);