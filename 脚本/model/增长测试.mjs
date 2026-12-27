import {readFileSync} from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {forecast as f,diagnose as d} from './增长.mjs';

const example=()=>JSON.parse(readFileSync(new URL('增长输入.json',import.meta.url)));
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,a+' vs '+b);
const seg={driver:'amount',name:'X',base:100,source:'M',amount:100,margin:30};
const pool={name:'P',unit:'件',initial:50,usable:100,life:2,projects:[]};
const job={name:'J',year:2026,quarter:1,size:50,cost:0,paid:0,committed:0,ramp:[100],source:'K'};
const vol={name:'X',driver:'volume',source:'M',base:100,startVolume:100,baseUnits:100,growth:0,price:1,unit:'件',divisor:1,pool:'P',margin:30};
const cohort={name:'X',driver:'cohort',source:'C',base:100,margin:30,openingBuyers:0,retention:100,newBuyers:[100,0],
  eligible:0,conversion:0,frequency:1,ticket:1,unit:'单',divisor:1};
const limited={...seg,pool:'P',pricePerCapacity:1};
function base(s=seg,p,years=1){
  const {company,version,code,demand,currency,asOf,scope,transition,baseYear,fiscalYearEnd,baseRevenue,evidence,rates}=example();
  return structuredClone({company,code,version,demand,currency,asOf,scope,transition,baseYear,fiscalYearEnd,baseRevenue,evidence,
    availableOn:asOf,baseStatus:'实际',years,unit:'元',rates:Object.fromEntries(Object.keys(rates).map(k=>[k,0])),
    segments:[s],pools:p?[p]:[]});
}
test('同量守恒，单位错配和金额覆盖均拒绝',()=>{
  const x=f(base(vol,pool))[0];
  assert.deepEqual([x.revenue,x.segments[0].deliveredUnits,x.pools[0].delivered],[50,50,50]);
  assert.deepEqual([x.pools[0].fulfillment,x.pools[0].ratedUse,x.pools[0].availableUse],[.5,1,1]);
  for(const extra of [{pricePerCapacity:2},{unit:'万件'},{unit:'万件',pricePerCapacity:2},{divisor:1000},{unit:'件/时'}])
    assert.throws(()=>f(base({...vol,...extra},pool)));
  const c=base({...vol,unit:'万件',startVolume:10000,baseUnits:10000,base:10,price:10,divisor:10000});
  delete c.segments[0].pool;c.unit='亿元';c.baseRevenue=10;
  near(f(c)[0].revenue,10);
  c.segments[0].divisor=1;assert.throws(()=>f(c),/倍率/);
});
test('多业务共享、季度分配、项目承接、量价分解',()=>{
  const c=base({...vol,base:50,startVolume:50,baseUnits:50,price:2},{...pool,initial:60});
  c.segments.push({...limited,base:50,name:'Y',amount:50});
  const row=f(c)[0];
  assert.deepEqual(row.segments.map(s=>s.revenue),[60,30]);
  assert.deepEqual(row.quarterRevenue,[22.5,22.5,22.5,22.5]);
  const project={...vol,driver:'project',teams:10,perTeam:2,iterations:2,winRate:50,units:5,price:2};
  delete project.startVolume;delete project.growth;
  const z=f(base(project,pool))[0].segments[0];
  assert.deepEqual([z.orders,z.volume,z.requested,z.deliveredUnits,z.revenue],[20,100,200,50,100]);
  const mix=f(base({...vol,growth:20,price:2},{...pool,initial:110}))[0].segments[0].change;
  near(mix.quantityEffect,10);near(mix.priceMixEffect,110);
});
test('未成交户不能留存，限产多单无分配依据拒绝',()=>{
  const c=base({...cohort,pool:'P'},{...pool,unit:'单',projects:[{...job,year:2027}]},2);
  assert.deepEqual(f(c).map(r=>[r.segments[0].intendedBuyers,r.segments[0].buyers,r.revenue]),[[100,50,50],[50,50,50]]);
  c.segments[0].frequency=2;assert.throws(()=>f(c),/多单/);
});
test('基期实付冻结，延后只移可撤销余额，折旧按转固批次',()=>{
  const c=base(limited,{...pool,projects:[{...job,cost:40,paid:40,prepay:4}]},3);
  for(const mode of ['plan','freeze','delay'])assert.deepEqual(f(c,mode).map(r=>r.capex),[0,0,0]);
  Object.assign(c.pools[0].projects[0],{paid:10,committed:8,prepay:0});
  assert.deepEqual(f(c,'delay').map(r=>r.capex),[8,22,0]);
  assert.deepEqual(f(c,'freeze').map(r=>r.capex),[8,0,0]);
  const dep=base(limited,{...pool,projects:[{...job,cost:100,ramp:[50,100]}]},3);
  assert.deepEqual(f(dep).map(r=>r.da),[25,50,25]);
  dep.pools[0].early=20;f(dep).forEach((r,i)=>near(r.da,[30,50,20][i]));
  delete c.pools[0].projects[0].paid;assert.throws(()=>f(c));
});
test('零销售不吞固定折旧，零分母不编同比，关闭转化诊断可复算',()=>{
  const c=base(limited,{...pool,initial:0,openingCost:20,normalVolume:50,remainingLife:1,projects:[job]},2);
  const [a,b]=f(c,'freeze');near(a.gross,-10);near(a.da,10);near(b.da,0);
  assert.equal(a.margin,null);assert.equal(b.growth,null);assert.equal(b.segments[0].points,null);
  assert.equal(d(c).years.length,2);
  const conv=base({...cohort,newBuyers:0,eligible:100,conversion:100});
  near(d(conv).years[0].conversionRevenue,100);
});
test('库存降价不冲固定折旧，亏损不预认税盾',()=>{
  const c=base({...limited,amount:0,base:50,inventory:{average:5,affected:100,markdown:50,follow:100}},
    {...pool,openingCost:20,normalVolume:50,remainingLife:2});
  c.segments.push({...seg,name:'service',base:50,amount:50});
  near(d(c).years[0].inventoryLoss,0);near(d(c).years[0].stressedNet,5);
  const loss=base({...seg,margin:-10});loss.rates.tax=25;
  loss.capital={opening:100,priorNopat:0,priorInvestment:1,netInterest:0,nonOperating:0};
  near(f(loss)[0].capital.nopat,-10);
});
test('截止日、期间及依据错误拒绝，累计桥仅作基期诊断',()=>{
  const c=example(),br=d(c).bridge;
  near(br.estimatedGross,29.4);near(br.estimatedNet,11.08);near(br.ttmRevenue,102);
  for(const change of [x=>x.asOf='2025-02-30',x=>x.availableOn='2025-03-31',x=>x.asOf='2024-01-01',
    x=>x.baseStatus='实际',x=>delete x.interim,x=>delete x.rates.tax,x=>x.rates.minority=null,
    x=>x.evidence=[],x=>x.segments[0].source='不明',x=>x.baseRevenue=90,x=>x.fiscalYearEnd='06-30',
    x=>x.evidence[0].asOf='2026-01-31',x=>x.segments[0].ai.excludedFromIndustry=false]){
    const v=example();change(v);assert.throws(()=>f(v));
  }
  const actual=base();actual.baseYear=2026;assert.throws(()=>f(actual));
});
test('行业份额上限、外生与交付递推区分',()=>{
  const s={name:'X',driver:'market',industry:0,premium:0,base:100,margin:30,marketBase:100,source:'M',
    recurrence:'交付',pool:'P',pricePerCapacity:1};
  const c=base(s,{...pool,projects:[job]},2);
  assert.deepEqual(f(c,'delay').map(r=>r.revenue),[50,50]);
  c.segments[0].recurrence='需求';assert.deepEqual(f(c,'delay').map(r=>r.revenue),[50,100]);
  c.segments[0].premium=10;assert.throws(()=>f(c),/市场总量/);
});
test('手算利润、少数与合并简化现金',()=>{
  const c=base({...seg,amount:120});
  c.rates={sales:2,admin:3,finance:1,research:3,surcharge:1,losses:1,other:1,tax:25,minority:10,da:2,capex:5,working:20};
  const r=f(c)[0];
  [120,36,24,6,18,16.2,2.4,6,4,10.4].forEach((x,i)=>near(x,r['revenue gross pretax tax profit net da capex working cash'.split(' ')[i]]));
});
