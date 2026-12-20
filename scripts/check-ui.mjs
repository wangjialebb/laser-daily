// Exercise our own generated document in an isolated DOM. No network or browser required.
import {JSDOM} from 'jsdom';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const app=readFileSync('app.txt','utf8').trim();
const html=readFileSync('docs/index.html','utf8');
const dom=new JSDOM(html,{url:app,runScripts:'outside-only'});
const w=dom.window, q=s=>w.document.querySelector(s);
w.scrollTo=()=>{};
w.HTMLElement.prototype.scrollIntoView=()=>{};
w.fetch=async()=>({ok:true,json:async()=>JSON.parse(q('#edition').textContent)});
w.eval(w.document.scripts[1].textContent);
const tick=()=>new Promise(resolve=>setTimeout(resolve,12));
q('.card a').click(); await tick();
assert.ok(q('.sheet figure img')?.src);
q('.sheet [data-save]').click();
q('nav a[href="#save"]').click();await tick();
assert.ok(q('.card a'));
q('nav a[href="#map"]').click();await tick();
q('button[data-station]').click();
assert.ok(q('#station .list a'));
q('nav a[href="#clock"]').click();await tick();
assert.ok(q('.month'));
q('nav a[href="#files"]').click();await tick();
q('[data-group]').click();
assert.ok(q('.card h3'));
console.log('Views: article with image, saved list, station to article, timeline, and topic filter passed');
w.close();

