// A self-contained, phone-width print edition of the public digest.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import sharp from 'sharp';

const path = name => new URL('../docs/' + name, import.meta.url);
const {day, stamp, items} = JSON.parse(readFileSync(path('applications.json'), 'utf8'));
const cover = readFileSync(path('figures/cover.jpg')).toString('base64');
const names = {SLR:'卫星激光测距', SDLR:'碎片激光测距', LTT:'激光时频传递',
  LIDAR:'激光雷达与测高', OPTICAL:'空间光通信与跟踪', HEL:'高能激光与激光武器'};
const rows = [...items].sort((a,b) => b.date.localeCompare(a.date));
const news = rows.filter(x => x.kind !== '观测报告');
const report = rows.find(x => x.kind === '观测报告');
const fresh = news.filter(x => x.date === day);
const added = news.filter(x => x.added === day && x.date !== day);
const selected = new Set();
const take = x => { if (x && selected.size < 11) selected.add(x); };
fresh.forEach(take);
const suitable = x => !selected.has(x) && x.summary;
for (const topic of Object.keys(names)) {
  if (![...selected].some(x => x.topic === topic))
    take(news.find(x => x.topic === topic && suitable(x)));
}
const fill = pool => {
  for (const x of pool) if (suitable(x)) take(x);
};
fill(added.slice(0, 2));
fill(news.filter(x => ['SLR','SDLR','LTT'].includes(x.topic)));
fill(added);
fill(news);
const order = x => x.date === day ? 0 : x.added === day ? 1 : 2;
const stories = [...selected].sort((a,b) => order(a)-order(b) || b.date.localeCompare(a.date));
if (report) stories.push(report);

const xml = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const units = s => Array.from(s).reduce((w,c) => w + (/[MW@%]/.test(c) ? 1 : /[a-zA-Z0-9]/.test(c) ? .68 : /[ .,;:!'/()-]/.test(c) ? .4 : 1),0);
function wrap(raw, limit, count) {
  const parts = String(raw || '').replace(/\s+/g,' ').trim()
    .match(/[a-zA-Z0-9]+(?:[./–-][a-zA-Z0-9]+)*(?:[%％])?|./gu) || [];
  const lines=[];
  let line='';
  function write(word) {
    if (line && units(line+word)>limit && !/^[，。？！、；：）》】,.;!?]/u.test(word)) {
      const keep = /[《（“【(]$/u.test(line) ? line.slice(-1) : '';
      lines.push((keep ? line.slice(0,-1) : line).trimEnd());
      line=keep;
    }
    line += line ? word : word.trimStart();
  }
  for(const part of parts) {
    if(units(part)>limit) Array.from(part).forEach(write);
    else write(part);
  }
  if(line) lines.push(line);
  if(lines.length>count) {
    lines.length=count;
    let last=lines[count-1];
    while(units(last)>limit-1) last=last.slice(0,-1);
    lines[count-1]=last.replace(/[，、；：（ ]+$/u,'')+'…';
  }
  return lines;
}

const ink='#102e43', teal='#006a62', amber='#96551b', sub='#476071';
const paper='#faf9f5', art=[];
function text(x,y,s,size,color=ink,bold=false,anchor='start') {
  art.push(`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${color}" font-size="${size}" font-weight="${bold?700:400}">${xml(s)}</text>`);
}
function box(x,y,w,h,c) {
  art.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`);
}
art.push(`<image x="0" y="0" width="960" height="350" preserveAspectRatio="xMidYMid slice" xlink:href="data:image/jpeg;base64,${cover}"/>`);
box(0,0,960,350,'url(#night)');
text(51,71,'SPACE LASER DAILY     /     研究速览',28,'#abe6d7',true);
text(46,181,'空间激光研究日报',70,'#ffffff',true);
text(51,254,day+'　'+stamp,33,'#f1f4f8');
text(912,323,'AI 封面示意',22,'#e6ecf5',false,'end');
box(0,350,960,110,'#e6efeb');
text(51,419,`今日新发 ${fresh.length}　 当日补录 ${added.length}　 本期选读 ${selected.size}`,33,teal,true);

let y=466;
for(const [index,r] of stories.entries()) {
  const observation=r===report;
  const color=['SLR','LTT','SDLR'].includes(r.topic)?teal:amber;
  const label=observation?'近期报告':r.date===day?'当日新发':r.added===day?'当日补录':'近期进展';
  y+=64;
  box(50,y-27,7,32,color);
  text(73,y,String(index+1).padStart(2,'0')+'   '+(names[r.topic]||r.topic)+'  ·  '+r.kind,28,color,true);
  text(909,y,r.date+'  '+label,27,sub,false,'end');
  y+=18;
  for(const s of wrap(r.title,20,3)) { y+=53; text(48,y,s,39,ink,true); }
  y+=12;
  let body=r.summary || '目前仅收录题录，详见原文。';
  if(observation && r.metrics?.values?.length) {
    const m=r.metrics;
    body=m.label+'（'+m.unit+'）　'+m.values.slice(0,4).map(([k,v])=>k+' 为 '+v).join('，')+'。'+(r.picture?.caption||'');
  }
  for(const s of wrap(body,24,5)) { y+=48; text(50,y,s,33,'#263f4e'); }
  y+=16;
  for(const s of wrap('来源　'+r.source,30,2)) { y+=36; text(51,y,s,26,sub); }
  y+=40;
  box(50,y,860,2,'#d9e1dc');
}
y+=22;
box(0,y,960,143,ink);
text(50,y+57,'公开资料中文摘编　·　每条日期均为原文发布日期',29,'#f7f7f1',true);
text(50,y+106,'近一年收录 '+items.length+' 条　　观测报告另列，数据以原文为准。',27,'#c2dadb');
const height=y+143;
const svg=`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="960" height="${height}" font-family="Noto Sans CJK SC, Noto Sans CJK JP, sans-serif" xml:lang="zh-CN">
<defs><linearGradient id="night"><stop stop-color="#071e35" stop-opacity=".94"/><stop offset="1" stop-color="#06182c" stop-opacity=".23"/></linearGradient></defs>
<rect width="960" height="${height}" fill="${paper}"/>${art.join('')}</svg>`;
const info=await sharp(Buffer.from(svg)).jpeg({quality:84,mozjpeg:true}).toFile(fileURLToPath(path('today.jpg')));
console.log('Mobile sheet',day,stories.length,'items',info.width,info.height,info.size,'bytes');
