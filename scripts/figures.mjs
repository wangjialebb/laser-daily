// Make small, uncropped web previews from the illustrated edition's credit list.
import sharp from 'sharp';
import {readFileSync, existsSync, mkdirSync} from 'node:fs';
const path='docs/figures/';
mkdirSync(path,{recursive:true});
const list=JSON.parse(readFileSync('figures.json','utf8'));
if(existsSync('archive.json')){
   for(const x of JSON.parse(readFileSync('archive.json','utf8')).items){
       if(x.open_figure)list.push(x.open_figure);
   }
}
const hosts=new Set(['media.esa.int','media.springernature.com','www.nasa.gov','images-assets.nasa.gov','mdpi-res.com','www.ga.gov.au',...['essd','angeo','amt','gmd','se','gi','adgeo','egusphere','epsd'].map(j=>j+'.copernicus.org'),'assets.science.nasa.gov','www.esa.int']);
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
         const im=await sharp(bytes).resize({width:900,height:740,fit:'inside',withoutEnlargement:true}).flatten({background:'#fff'}).jpeg({quality:82,mozjpeg:true}).toFile(file);
         console.log('Figure',item.name,im.width,im.height,im.size);
         break;
      } catch(e) {console.log('Figure',item.name,'unavailable',String(e).slice(0,85))}
   }
}
if(!existsSync(path+'cover.jpg'))await sharp("docs/observatory.jpg").resize({width:1100,withoutEnlargement:true}).jpeg({quality:84,mozjpeg:true}).toFile(path+'cover.jpg');
for(let n=0;n<list.length;n+=2)await Promise.all(list.slice(n,n+2).map(preview));


for (const sheet of 'abcdefghi') {
   const file='art/sheet-'+sheet+'.jpg';
   const n=sheet==='f'?3:4;
   if (!existsSync(file))continue;
   const {width,height}=await sharp(file).metadata();
   for(let i=0;i<n*n;i++){
      const out=path+'art-'+sheet+i+'.jpg';
      if(existsSync(out)) continue;
      await sharp(file).extract({
         left:Math.round(i%n*width/n)+4,top:Math.round(Math.floor(i/n)*height/n)+4,
         width:Math.floor(width/n)-8,height:Math.floor(height/n)-8
      }).jpeg({quality:90,mozjpeg:true}).toFile(out);
   }
}
if (!existsSync(path+'land.txt')) {
   const {feature}=await import('topojson-client');
   const t=JSON.parse(readFileSync('node_modules/world-atlas/land-110m.json','utf8'));
   let d='';
   const land=feature(t,t.objects.land);
   for(const f of land.features||[land]){
      const g=f.geometry;
      for (const poly of (g.type==='Polygon'?[g.coordinates]:g.coordinates)){
          for(const ring of poly)d+='M'+ring.map(([x,y])=>Math.round(2*(180+x)*10)/10+','+Math.round(2*(90-y)*10)/10).join(' ')+'Z';
      }
   }
   if(d.length>200) (await import('node:fs')).writeFileSync(path+'land.txt',d);
}

