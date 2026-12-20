// Make small, uncropped web previews from the illustrated edition's credit list.
import sharp from 'sharp';
import {readFileSync, existsSync, mkdirSync} from 'node:fs';
const path='docs/figures/';
mkdirSync(path,{recursive:true});
const list=JSON.parse(readFileSync('figures.json','utf8'));
const hosts=new Set(['media.springernature.com','www.nasa.gov','images-assets.nasa.gov','mdpi-res.com']);
async function preview(item) {
   if(!/^[a-z0-9-]+$/.test(item.name))return;
   const file=path+item.name+'.jpg';
   if(existsSync(file))return;
   let links=[item.image];
   if(item.image.includes('springernature.com')) links.push(item.image.includes('/full/')?item.image.replace('/full/','/lw685/'):item.image.replace('/lw685/','/full/'));
   if(item.name==='lageos')links.push('https://images-assets.nasa.gov/image/7667283/7667283~orig.jpg');
   for (const link of links) {
      const url=new URL(link);
      if(url.protocol!=='https:'||!hosts.has(url.hostname))continue;
      try{
         const res=await fetch(url,{headers:{'User-Agent':'LaserDaily/1.0 (open research figures, attribution provided)'},signal:AbortSignal.timeout(16000)});
         if(!res.ok)throw Error('HTTP '+res.status);
         const bytes=Buffer.from(await res.arrayBuffer());
         const im=await sharp(bytes).resize({width:850,height:740,fit:'inside',withoutEnlargement:true}).flatten({background:'#fff'}).jpeg({quality:83,mozjpeg:true}).toFile(file);
         console.log('Figure',item.name,im.width,im.height,im.size);
         break;
      } catch(e) {console.log('Figure',item.name,'unavailable',String(e).slice(0,85))}
   }
}
if(!existsSync(path+'cover.jpg'))await sharp("docs/observatory.jpg").resize({width:1100,withoutEnlargement:true}).jpeg({quality:84,mozjpeg:true}).toFile(path+'cover.jpg');
for(let n=0;n<list.length;n+=2)await Promise.all(list.slice(n,n+2).map(preview));

