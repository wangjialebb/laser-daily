// CPU-only translation. No article text is sent to a translation service.
import { pipeline, env } from '@huggingface/transformers';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {homedir} from 'node:os';
env.cacheDir=join(homedir(),'.cache','laser-zh');
env.allowLocalModels=false;
const lines=JSON.parse(readFileSync(0,'utf8'));
const translate=await pipeline('translation','Xenova/opus-mt-en-zh',{dtype:'q8',device:'cpu'});
const out=[];
for(const s of lines){
    const result=await translate(s,{max_new_tokens:Math.min(240,Math.max(50,s.length)),num_beams:3,repetition_penalty:1.06});
    out.push(result[0].translation_text || '');
}
console.log('TRANSLATED '+JSON.stringify(out));
