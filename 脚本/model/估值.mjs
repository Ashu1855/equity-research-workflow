function requireInput(condition, why) {
  if (!condition) throw Error(why);
}
const positive = v => Number.isFinite(v) && v > 0;
// 数学内核。通过 model.py 核对情景、现金桥和折现结果，来源须人工复核。
import {readFileSync} from 'node:fs';
function keys(x,allowed,label){
  requireInput(x && typeof x==='object' && !Array.isArray(x) &&
    Object.keys(x).every(k=>allowed.split(' ').includes(k)),label+'存在未支持字段');
}
function value({schema,terms,rows},stress=false) {
  requireInput(schema==='ordinary-equity-2','仅接受已按普通股口径转换的计算行');
  keys(terms,'discountPct multiples price shares bridge perpetualGrowthPct firstStableCash parts transition sensitivityPct','估值');
  const {shares,discountPct,multiples,bridge,price,perpetualGrowthPct,firstStableCash}=terms;
  requireInput(positive(shares) && positive(discountPct) && Number.isFinite(bridge),'股本、折现率或调整净额不合法');
  requireInput(price===undefined || positive(price),'比较价格应大于零');
  requireInput(Array.isArray(rows)&&rows.length,'缺普通股利润和现金');
  const r=discountPct/100, end=rows.at(-1), factor=(1+r)**rows.length;
  const cash=rows.map((row,i)=>{
    keys(row,'year revenue ordinary available engineCash engineNet','普通股行');
    const {year,ordinary,available,engineCash,engineNet,revenue}=row;
    requireInput([ordinary,available,engineCash,engineNet,revenue].every(Number.isFinite)
      && Number.isInteger(year) && year===rows[0].year+i,'年度或经济口径缺失');
    return {...row,profitDelta:ordinary-engineNet,cashDelta:available-engineCash,pv:available/(1+r)**(i+1)};
  });
  const explicitPV=cash.reduce((a,b)=>a+b.pv,0);
  const calc=terminal=>{
    const terminalPV=terminal/factor;
    const equity=explicitPV+terminalPV+bridge;
    requireInput(Number.isFinite(equity/shares),'现值超出可计算范围');
    return {terminal,terminalPV,equity,perShare:equity/shares,
      terminalWeightPct:equity>0?100*terminalPV/equity:null};
  };
  const result={cash,explicitPV};
  requireInput(Array.isArray(multiples) && multiples.every(positive),'倍数必须是正数数组');
  if(multiples.length){
    requireInput(positive(end.ordinary),'终年普通股利润非正，不能按市盈率定价');
    result.exitPE=multiples.map(pe=>{
      const row={pe,...calc(end.ordinary*pe)};
      if(price!=null) {
        const required=(price*shares-bridge-explicitPV)*factor;
        row.requiredNet=required/pe;
        row.requiredMarginPct=positive(end.revenue)?row.requiredNet/end.revenue*100:null;
        row.requiredWithCash=(required+end.ordinary)/(pe+1);
        row.upsidePct=100*(row.perShare/price-1);
      }
      return row;
    });
    if(price!=null)result.impliedExitPE=(price*shares-bridge-explicitPV)*factor/end.ordinary;
  }
  if('perpetualGrowthPct' in terms || 'firstStableCash' in terms){
    requireInput(positive(end.ordinary),'亏损至终年须另证扭亏路径，不能直接套正永续现金');
    requireInput(Number.isFinite(perpetualGrowthPct) && perpetualGrowthPct > -100 &&
      perpetualGrowthPct<discountPct && positive(firstStableCash),'永续增长率须低于权益折现率，并明确首个稳定年股东现金');
    result.stableDCF=calc(firstStableCash/(r-perpetualGrowthPct/100));
  }
  if('transition' in terms) {
    const t=terms.transition;
    keys(t,'durations growthPcts incrementalROEPct stableGrowthPct stableROEPct','过渡期');
    requireInput(positive(t.stableROEPct),'稳定ROE缺失');
    requireInput(positive(end.ordinary) && Array.isArray(t.durations) && t.durations.length &&
      t.durations.every(n=>Number.isInteger(n)&&n>=0&&n<=80),'过渡期需要正普通股利润和明确年数');
    const g=t.stableGrowthPct/100,roe=t.stableROEPct/100;
    requireInput(Number.isFinite(t.stableGrowthPct) && Number.isFinite(t.stableROEPct) &&
      positive(roe)&&g>=0&&g<r&&g<roe,'成熟增长率必须小于权益回报率和稳定 ROE');
    requireInput(Array.isArray(t.growthPcts)&&t.growthPcts.length>0 && positive(t.incrementalROEPct) &&
      t.growthPcts.every(rate=>Number.isFinite(rate)&&rate>=0&&rate<=t.incrementalROEPct),
      '高速期所需留存超过当期盈利或增速无效');
    result.transition=t.growthPcts.flatMap(rate=>t.durations.map(years=>{
      const reinvestment=rate/t.incrementalROEPct;
      let net=end.ordinary, phasePV=0;
      for(let j=1;j<=years;j++) {
        net*=1+rate/100;
        phasePV+=net*(1-reinvestment)/(1+r)**j;
      }
      const nextCash=net*(1+g)*(1-g/roe);
      const maturityPV=nextCash/(r-g)/(1+r)**years;
      const exit=phasePV+maturityPV;
      return {growthPct:rate,years,reinvestmentPct:reinvestment*100,phasePV,maturityPV,
        nextCash,impliedPE:exit/end.ordinary,...calc(exit)};
    }));
  }
  if('parts' in terms) {
    const p=terms.parts;
    keys(p,p.basis==='EV/EBIT'?'basis year items groupEBIT netDebt minorityValue':'basis year items','分部');
    requireInput(['PE','EV/EBIT'].includes(p.basis) && p.year===end.year &&
      Array.isArray(p.items) && p.items.length>0,'分部估值需统一口径并与终年一致');
    const ids=new Set();
    const items=p.items.map(s=>{
      keys(s,'name profit multiple reason corporate','分部项目');
      requireInput(!('corporate' in s)||typeof s.corporate==='boolean','总部标记只能为布尔值');
      requireInput(typeof s.name==='string'&&s.name.trim()&&!ids.has(s.name.trim())&&
        Number.isFinite(s.profit)&&typeof s.reason==='string'&&s.reason.trim(),'分部名称重复、缺少利润或理由');
      ids.add(s.name.trim());
      requireInput(positive(s.multiple),'不支持无独立口径的固定终值或负倍数');
      requireInput(s.profit>=0||s.corporate===true,'亏损业务需另做剩余价值评估');
      return {...s,component:s.profit*s.multiple};
    });
    const totalProfit=items.reduce((a,b)=>a+b.profit,0);
    const enterprise=p.basis==='EV/EBIT';
    if(enterprise){
      requireInput(Number.isFinite(p.groupEBIT)&&Number.isFinite(p.netDebt)&&Number.isFinite(p.minorityValue)&&p.minorityValue>=0&&bridge===0,
        'EV 法须给出同年 EBIT、净债务和非负少数权益，禁叠加期初桥');
    }else requireInput(p.netDebt==null&&p.minorityValue==null&&p.groupEBIT==null,'股权法不得再扣债务和少数股权');
    const reference=enterprise?p.groupEBIT:end.ordinary;
    requireInput(Math.abs(totalProfit-reference)<=1e-6*Math.max(1,Math.abs(reference)),
      '分部利润含总部及抵销后与集团不符，请先勾稽');
    const before=items.reduce((a,b)=>a+b.component,0);
    const terminal=before-(enterprise?p.netDebt+p.minorityValue:0);
    result.parts={basis:p.basis,items,totalProfit,before,...calc(terminal)};
  }
  requireInput(result.exitPE || result.stableDCF || result.transition || result.parts,'请选择至少一种终值方法');
  if(!stress) {
    const rates=terms.sensitivityPct;
    requireInput(Array.isArray(rates) && rates.some(x=>x>discountPct) && rates.every(positive),
      '至少提供一个更高的有效折现率作压力测试');
    result.stress=rates.map(discountPct=>{
      const {cash, ...test}=value({schema,terms:{...terms,discountPct},rows},true);
      return {discountPct,...test};
    });
  }
  if(price!=null) {
    result.marketCap=shares*price;
    result.forwardPE=positive(rows[0].ordinary)?result.marketCap/rows[0].ordinary:null;
  }
  result.warnings=[];
  const leading=[...result.exitPE??[],result.stableDCF,result.parts,...result.transition??[]].filter(Boolean);
  if(cash.some(c=>c.available<0))result.warnings.push('显性期普通股现金缺口，须核实资金来源和股本变化。');
  if(leading.some(k=>k.equity<=0))result.warnings.push('权益非正，负值仅表示资金缺口。');
  const gaps=[perpetualGrowthPct,terms.transition?.stableGrowthPct].filter(Number.isFinite).map(g=>discountPct-g);
  if(gaps.length){
    result.minSpreadPct=Math.min(...gaps);
    if(result.minSpreadPct<1) result.warnings.push('永续利差不足1个百分点，终值高度敏感。');
  }
  if(result.impliedExitPE!=null && result.impliedExitPE<=0)
    result.warnings.push('显性现金与调整已覆盖比较市值，反推倍数缺乏正盈利定价含义。');
  if(leading.some(row=>row.terminalWeightPct>90))
    result.warnings.push('部分情景终值占比超过 90%，重点复核增长持续年限与折现率。');
  JSON.stringify(result,(k,v)=>{
    requireInput(typeof v!=='number'||Number.isFinite(v),'数值超出可计算范围 '+k);
    return v;
  });
  return result;
}

try{
  const data=JSON.parse(readFileSync(0,'utf8'));
  console.log(JSON.stringify(value(data)));
} catch(e) { console.error(e.message); process.exitCode=1; }
