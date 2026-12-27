import {readFileSync} from 'node:fs';
import {forecast,diagnose} from './增长.mjs';

try {
  const input=JSON.parse(readFileSync(0,'utf8'));
  const run=fn=>Object.fromEntries(['plan','delay','freeze'].map(mode=>[mode,fn(input,mode)]));
  const output={input,scenarios:run(forecast),diagnostics:run(diagnose)};
  console.log(JSON.stringify(output,(k,v)=>{
    if(typeof v==='number'&&!Number.isFinite(v))throw Error('计算溢出 '+k);
    return v;
  }));
} catch(e) {console.error(e.message);process.exitCode=1;}
