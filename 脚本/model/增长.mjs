// growth-2. Rates use percentage points. Unit prices are in CNY per single item.
export const scales = Object.freeze({'元':1,'万元':1e4,'百万元':1e6,'亿元':1e8});
const date = x=>typeof x==='string' && /^\d{4}-\d\d-\d\d$/.test(x) &&
  Number.isFinite(Date.parse(x)) && new Date(x).toISOString().startsWith(x);
function quantity(unit) {
  // No implicit conversions for composite units or prices per thousand.
  const m=/^(万|亿)?(件|台|单|吨|辆|米|平方米|点|片|套|颗|人次|小时|千克|千瓦时)$/.exec(unit);
  check(m,'数量单位未支持，须先有据换算为单一物量');
  return m[1]==='万'?1e4:m[1]==='亿'?1e8:1;
}
const sum = xs => xs.reduce((a,b) => a+b,0);
const at = (v,i) => Array.isArray(v) ? v[i] : v;

function check(ok, msg) {
  if (!ok) throw new Error(msg);
}
function close(a,b,label) {
  check(Math.abs(a-b) < 1e-8 * Math.max(1,Math.abs(b)), label+'不匹配');
}
function fields(obj,allowed,label) {
  check(obj && typeof obj==='object' && !Array.isArray(obj),label+' 必须为对象');
  for (const k of Object.keys(obj)) check(allowed.split(' ').includes(k),label+' 包含未支持字段 '+k);
}
function number(x,label,min=-Infinity,max=Infinity) {
  check(Number.isFinite(x) && x>=min && x<=max,label+' 数字超出范围或缺失');
}
function name(x,label) {
  check(typeof x==='string' && x.trim().length>0,label+' 不能为空');
}
const drivers = {
  growth:'growth startRevenue recurrence',
  amount:'amount',
  volume:'startVolume growth price divisor unit',
  customer:'unit customers frequency ticket divisor',
  project:'teams perTeam iterations units winRate price divisor unit',
  cohort:'unit unitCase openingBuyers retention newBuyers eligible conversion frequency ticket divisor',
  market:'industry premium ai recurrence marketBase'
};
export function validate(c) {
  fields(c,'code demand currency fiscalYearEnd availableOn scope transition company version asOf unit baseYear years baseRevenue baseStatus segments pools weights rates region evidence interim targetGrowth capital','配置');
  for (const k of ['company','version','unit','baseStatus','asOf']) name(c[k],k);
  check(/^\d{4}-\d{2}-\d{2}$/.test(c.asOf) && Number.isFinite(Date.parse(c.asOf)) &&
    new Date(c.asOf).toISOString().startsWith(c.asOf),'资料日期必须为 YYYY-MM-DD');
  check(Number.isInteger(c.baseYear)&&c.baseYear>=1900 && c.baseYear<3000,'基年无效');
  check(typeof c.code==='string' && /^[A-Z0-9.]{1,24}$/.test(c.code),'保留证券代码前导零');
  check(['压力','基准','上行'].includes(c.demand),'需求情景无效');
  check(c.currency==='CNY' && Object.hasOwn(scales,c.unit) && c.fiscalYearEnd==='12-31','仅支持人民币自然年和指定单位');
  check(date(c.availableOn) && c.availableOn<=c.asOf,'资料可得日晚于截止日');
  check(/^\d{8}-v[1-9]\d*$/.test(c.version) && date(c.version.replace(/(\d{4})(\d\d)(\d\d)-.*/,'$1-$2-$3')),'版号无效');
  name(c.scope,'并表范围');name(c.transition,'基期到预测期量价与利润率衔接依据');
  check(['实际','估计'].includes(c.baseStatus),'基期须明确实际或估计');
  check(c.baseStatus==='实际'?c.availableOn>=c.baseYear+'-12-31' && c.interim===undefined:
    c.interim && c.availableOn>=c.baseYear+'-01-01','基期实际未到期或估计缺少累计依据');
  check(Number.isInteger(c.years)&&c.years>=1&&c.years<=30,'预测年数应为 1 至 30');
  number(c.baseRevenue,'合并基数',1e-10);
  const series=(x,label,min,max,n=c.years)=>{
    if (Array.isArray(x)) check(x.length===n,label+' 需要 '+n+' 个年度值');
    for(let i=0;i<n;i++) number(at(x,i),label,min,max);
  };
  check(Array.isArray(c.segments)&&c.segments.length,'缺少业务');
  check(c.pools===undefined||Array.isArray(c.pools),'产能组格式错误');
  if(c.weights!==undefined) {
    check(Array.isArray(c.weights)&&c.weights.length===4,'季度权重应有四项');
    series(c.weights,'季度权重',0,100,4);
    close(sum(c.weights),100,'季度权重与 100% ');
  }
  if(c.interim!==undefined) {
    const h=c.interim;
    fields(h,'priorAnnual priorYtd months ytdRevenue ytdGross ytdNet recentRevenue recentMonths remainingMargin remainingNetMargin','年内披露');
    check(Number.isInteger(h.months)&&h.months>=1&&h.months<12,'已披露月份应为 1–11');
    const end=new Date(Date.UTC(c.baseYear,h.months,0)).toISOString().slice(0,10);
    check(c.availableOn>=end,'已披露期间晚于资料可得日');
    number(h.priorAnnual,'上年全年收入',0);
    number(h.priorYtd,'上年同期收入',0,h.priorAnnual);
    number(h.ytdRevenue,'累计收入',0,c.baseRevenue);
    number(h.ytdGross,'累计毛利',-Infinity,h.ytdRevenue);
    number(h.ytdNet,'累计归母');
    number(h.remainingMargin,'剩余期间毛利率',-200,100);
    number(h.remainingNetMargin,'剩余期间归母净利率');
    check(Number.isInteger(h.recentMonths)&&h.recentMonths>=1&&h.recentMonths<=h.months,'近期月份应在已披露范围内');
    number(h.recentRevenue,'近期收入',0,h.ytdRevenue);
  }
  if(c.targetGrowth!==undefined) series(c.targetGrowth,'集团增长目标',-100);
  if(c.capital!==undefined) {
    fields(c.capital,'opening priorNopat priorInvestment netInterest nonOperating','经营资本');
    number(c.capital.opening,'期初经营资本',1e-12);
    number(c.capital.priorNopat,'基年税后经营利润');
    number(c.capital.priorInvestment,'基年新增投资');
    series(c.capital.netInterest,'净融资利息');
    series(c.capital.nonOperating,'非经营净收益');
  }
  const pools=new Set(), names=new Set();
  for(const p of c.pools??[]) {
    fields(p,'name unit initial usable projects life openingCost remainingLife normalVolume early', '产能组');
    name(p.name,'产能组');name(p.unit,'产能单位');quantity(p.unit);
    check(!pools.has(p.name),'重复产能组 '+p.name);pools.add(p.name);
    number(p.initial,'初始年产能',0);series(p.usable,'交付上限',0,100);
    if(p.early!==undefined)number(p.early,'提前转固',0,100);
    check(Number.isInteger(p.life)&&p.life>=1&&p.life<=100,'折旧年限须为整年');
    if(p.openingCost!==undefined)number(p.openingCost,'存量设备原值',0);
    if(p.remainingLife!==undefined)check(p.openingCost>0,'剩余折旧须给出存量原值');
    if(p.openingCost||p.remainingLife!==undefined)check(Number.isInteger(p.remainingLife)&&p.remainingLife>0&&p.remainingLife<=p.life,'须列存量剩余折旧年限');
    if(p.openingCost || p.normalVolume!==undefined) number(p.normalVolume,'参考年销量',1e-10);
    check(Array.isArray(p.projects),'缺少项目数组');
    const projects=new Set();
    for (const j of p.projects) {
      fields(j,'name year quarter size ramp cost prepay source paid committed','投产项目');
      name(j.name,'项目名');check(!projects.has(j.name),'同组项目重名');projects.add(j.name);
      check(Number.isInteger(j.year)&&j.year>c.baseYear&&j.year<=3100,'新增项目必须在基年后投产');
      check(Number.isInteger(j.quarter)&&j.quarter>=1&&j.quarter<=4,'季度必须为 1–4');
      number(j.size,'新增年产能',0);number(j.cost,'设备额',0);
      check(j.size>0||j.cost===0,'零产能项目应同时清零投资');
      number(j.paid,'基期末实付',0,j.cost);
      number(j.committed,'不可撤销待付',0,j.cost-j.paid);
      name(j.source,'项目投产及付款依据');
      check(Array.isArray(j.ramp) && j.ramp.at(-1)===100,'项目须列完整爬坡至100%');
      check(j.prepay!==null && Number.isInteger(j.prepay??0)&&(j.prepay??0)>=0&&(j.prepay??0)<=120,'预付季数无效');
      j.ramp.forEach((x,i)=>number(x,'逐年释放率',j.ramp[i-1]??0,100));

    }
  }
  for(const s of c.segments) {
    check(s && typeof s.driver==='string' && Object.hasOwn(drivers,s.driver),'不支持的业务驱动');
    fields(s,'name base margin driver pool pricePerCapacity source carry inventory baseUnits '+drivers[s.driver],'业务 '+s.name);
    name(s.name,'业务');check(!names.has(s.name),'重复业务 '+s.name);names.add(s.name);
    number(s.base,s.name+' 基期',0);series(s.margin,s.name+' 毛利率',-200,100);
    name(s.source,s.name+' 依据');
    if(s.baseUnits!==undefined){
      check(['customer','cohort','volume','project'].includes(s.driver),'仅量价与客户模型可填写基年实际交付数量');
      number(s.baseUnits,'全年基期数量',0);
      check(s.baseUnits>0||s.base===0,'有收入的基期应填写正数量');
    }
    if(['growth','market'].includes(s.driver))
      check(['交付','需求'].includes(s.recurrence),'明确上年交付递推或外生需求递推');
    if(s.driver==='growth'||s.driver==='volume') series(s.growth,s.name+' 增长率',-100);
    if(s.driver==='growth' && s.startRevenue!==undefined) number(s.startRevenue,'年化收入',0);
    if(s.driver==='amount') series(s.amount,'收入',0);
    if(s.driver==='volume') {
      number(s.startVolume,'起始销量',0);name(s.unit,'数量单位');series(s.price,'单价',1e-10);
    }
    if(s.driver==='project') {
      for(const k of ['teams','perTeam','iterations','units']) series(s[k],k,0);
      series(s.winRate,'承接比例',0,100);
      name(s.unit,'数量单位');series(s.price,'单价',1e-10);
    }
    if(s.driver==='cohort') {
      if(s.unitCase!==undefined){
        fields(s.unitCase,'acquisition customerDiscount netContribution','客户价值');
        number(s.unitCase.acquisition,'单客获客成本',0);
        number(s.unitCase.customerDiscount,'客户现金折现率',0,100);
        series(s.unitCase.netContribution,'每活跃客户净现金');
      }
      number(s.openingBuyers,'前期付费客户',0);
      for(const k of ['retention','conversion']) series(s[k],k,0,100);
      for(const k of ['newBuyers','eligible','frequency','ticket']) series(s[k],k,0);
    }
    if(s.carry!==undefined) {
      fields(s.carry,'high keep','毛利改善');
      number(s.carry.high,'观察期毛利率',-200,100);
      series(s.carry.keep,'保留比例',0,100);
    }
    if(s.inventory!==undefined) {
      fields(s.inventory,'average affected markdown follow','库存');
      series(s.inventory.average,'平均库存成本',1e-12);
      for(const k of ['affected','markdown','follow']) series(s.inventory[k],k,0,100);
    }
    if(s.driver==='customer') for(const k of ['customers','frequency','ticket']) series(s[k],k,0);
    if(['customer','volume','cohort','project'].includes(s.driver)) {
      name(s.unit,'物量单位');
      check(s.divisor===scales[c.unit]/quantity(s.unit),'单价须为元/基本单位，物量与金额倍率不符');
      if(['customer','cohort'].includes(s.driver)){
        check(/^(万|亿)?单$/.test(s.unit),'客户按订单数量计量');
        series(s.ticket,'付费客单价',1e-12);
        series(s.frequency,'付费客户频次',1);
      }
    }
    if(s.driver==='market') {
      series(s.industry,'行业增速',-100);series(s.premium,'相对增幅',-100);
      number(s.marketBase,'同口径市场基数',Math.max(s.base,1e-12));
      if(s.ai!==undefined) {
        fields(s.ai,'reach projects fewer excludedFromIndustry source','AI');
        check(s.ai.excludedFromIndustry===true,'行业增速需剔除同项冲击');
        name(s.ai.source,'剔除技术冲击的依据');
        check(Array.isArray(s.ai.reach),'AI 占比需包含基年及预测年');
        series(s.ai.reach,'受影响占比',0,100,c.years+1);
        number(s.ai.projects,'新增项目',-99);number(s.ai.fewer,'减少迭代',-100,99);
      }
    }
    if(s.pool!==undefined) {
      check(pools.has(s.pool),'找不到产能组 '+s.pool);
      if(s.unit!==undefined) {
        check(s.unit===c.pools.find(p=>p.name===s.pool).unit,'销售与产能的数量单位不一致');
        check(s.pricePerCapacity===undefined,'物量不可用单位产能收入覆盖');
      } else series(s.pricePerCapacity,s.name+' 单位产能对应收入（报表单位/池单位）',1e-12);
    } else check(s.pricePerCapacity===undefined,'单位产能收入缺少对应产能组');
  }
  for(const p of pools) check(c.segments.some(s=>s.pool===p),'未使用产能组 '+p);
  close(sum(c.segments.map(s=>s.base)),c.baseRevenue,'基期各业务与合并收入');
  if(c.region!==undefined) {
    fields(c.region,'overseas gap baseline','地区');
    series(c.region.overseas,'海外占比',0,100);series(c.region.gap,'海外毛利差',-100,100);
    number(c.region.baseline,'基期海外占比',0,100);
  }
  fields(c.rates,'sales admin finance research surcharge losses other tax capex da working minority','费率');
  for(const k of ['sales','admin','finance','research','surcharge','losses','other','tax','capex','da','working','minority'])
    series(c.rates[k],k,['finance','other','working'].includes(k)?-100:0,k==='capex'?500:100);
  check(Array.isArray(c.evidence)&&c.evidence.length,'请区分已知数据和情景假设');
  const ids=new Set();
  for(const e of c.evidence) {
    fields(e,'kind id coverage note source review asOf threshold','证据');
    for(const k of ['id','coverage','threshold'])name(e[k],'证据 '+k);
    check(!ids.has(e.id) && date(e.asOf) && e.asOf<=c.asOf && date(e.review) && e.review>c.asOf,'证据编号重复、越期或复核日无效');
    ids.add(e.id);
    check(['事实','假设','用户观点'].includes(e.kind),'证据类别无效');
    for(const k of ['note','source','review']) name(e[k],'证据 '+k);
  }
  for(const s of c.segments) {
    check(ids.has(s.source),'业务未引用有效证据编号');
    if(s.ai) check(ids.has(s.ai.source) && s.ai.source!==s.source,'技术冲击需要独立证据编号');
  }
  for(const p of c.pools??[])for(const j of p.projects)check(ids.has(j.source),'项目证据缺失');
}

// A new segment may have zero prior revenue. Its growth is undefined, its contribution is not.
function demand(s,i,prior,prev) {
  const growth=1+at(s.growth,i)/100;
  const previous=s.recurrence==='需求' && i?prior.requested:prior.revenue;
  switch(s.driver) {
    case 'amount': return {requested:at(s.amount,i)};
    case 'growth': return {requested:(i?previous:s.startRevenue??s.base)*growth};
    case 'customer': {
      const orders=at(s.customers,i)*at(s.frequency,i);
      return {orders,requested:orders*at(s.ticket,i)/s.divisor};
    }
    case 'volume': {
      const volume=(prev??s.startVolume)*growth;
      return {volume,requested:volume*at(s.price,i)/s.divisor};
    }
    case 'project': {
      const work=at(s.teams,i)*at(s.perTeam,i);
      const orders=work*at(s.iterations,i)*at(s.winRate,i)/100;
      const volume=orders*at(s.units,i);
      return {work,orders,volume,requested:volume*at(s.price,i)/s.divisor};
    }
    case 'cohort': {
      const retained=(prior.buyers??s.openingBuyers)*at(s.retention,i)/100;
      const acquired=at(s.newBuyers,i), converted=at(s.eligible,i)*at(s.conversion,i)/100;
      const buyers=retained+acquired+converted;
      const orders=buyers*at(s.frequency,i);
      return {retained,acquired,converted,intendedBuyers:buyers,orders,requested:orders*at(s.ticket,i)/s.divisor};
    }
    case 'market': {
      const effect=t=>s.ai?1+s.ai.reach[t]/100*((1+s.ai.projects/100)*(1-s.ai.fewer/100)-1):1;
      const market=(1+at(s.industry,i)/100)*effect(i+1)/effect(i);
      const marketSize=(prior.marketSize??s.marketBase)*market;
      const requested=previous*market*(1+at(s.premium,i)/100);
      check(requested<=marketSize+1e-9,'需求超过市场总量，请检查份额口径');
      return {marketGrowth:(market-1)*100,marketSize,requested};
    }
  }
}

// A pool shares quarterly slots across all eligible products, in proportion to requested units.
function capacity(c,p,i,mode,need) {
  const quarters=[];
  for(let q=0;q<4;q++) {
    const t=4*i+q;
    let rated=p.initial,cost=i<(p.remainingLife??0)?p.openingCost:0,investment=0;
    for(const j of p.projects) {
      const plan=4*(j.year-c.baseYear-1)+j.quarter-1;
      const start=plan+(mode==='delay'?4:0);
      // 已付不移动。不可撤销余额按原窗口支付，仅可撤销部分随投产窗口移动。
      const pay=(when,amount)=>{
        if(!j.prepay)return t===when?amount:0;
        const first=Math.max(0,when-j.prepay);
        return when===0?(t===0?amount:0):(t>=first && t<when?amount/(when-first):0);
      };
      investment+=pay(plan,j.committed);
      if(mode==='freeze')continue;
      investment+=pay(start,j.cost-j.paid-j.committed);
      const elapsed=t-start;
      if(elapsed<0)continue;
      const fraction=j.ramp[Math.min(j.ramp.length-1,Math.floor(elapsed/4))]/100;
      rated+=j.size*fraction;
      // 每批从实际转固季开始折满寿命，提前转固份额只在首批计一次。
      const early=(p.early??0)/100;
      for(let k=0;k<j.ramp.length && elapsed>=4*k;k++){
        const delta=(j.ramp[k]-(j.ramp[k-1]??0))/100;
        if(elapsed-4*k<4*p.life)cost+=j.cost*(delta*(1-early)+(k===0?early:0));
      }
    }
    const required=need*(c.weights?.[q]??25)/100;
    const ceiling=rated*at(p.usable,i)/400;
    quarters.push({rated,required,ceiling,delivered:Math.min(required,ceiling),depreciation:cost/p.life/4,investment});
  }
  const total=k=>sum(quarters.map(o=>o[k]));
  const delivered=total('delivered'),depreciation=total('depreciation');
  const rated=total('rated')/4,available=total('ceiling');
  return {ratedUse:rated?delivered/rated:null,availableUse:available?delivered/available:null,available,
    name:p.name,unit:p.unit,quarters,rated:total('rated')/4,delivered,need,shortage:Math.max(0,need-delivered),
    fulfillment:need?delivered/need:null,investment:total('investment'),depreciation,
    adjustment:depreciation-(p.openingCost??0)/p.life*delivered/(p.normalVolume??1)};
}

export function forecast(c,mode='plan') {
  validate(c);
  check(['plan','delay','freeze'].includes(mode),'产能情景无效');
  let last=c.segments.map(s=>({revenue:s.base})),prior=c.baseRevenue;
  const output=[];
  for(let i=0;i<c.years;i++) {
    const ask=c.segments.map((s,j)=>demand(s,i,last[j],last[j].volume));
    const pools=(c.pools??[]).map(p=>{
      const units=c.segments.map((s,j)=>s.pool!==p.name?0:
        (ask[j].volume??ask[j].orders??ask[j].requested/at(s.pricePerCapacity,i)));
      const pool=capacity(c,p,i,mode,sum(units));
      const members=c.segments.filter(s=>s.pool===p.name).length;
      c.segments.forEach((s,j)=>{
        if(s.pool!==p.name) return;
        // A silent factory still depreciates. Allocate by capacity use, or evenly if idle.
        ask[j].adjustment=pool.adjustment*(pool.need?units[j]/pool.need:1/members);
        ask[j].fulfillment=pool.fulfillment;
        ask[j].poolUnits=units[j];
      });
      return pool;
    });
    const share=c.region?at(c.region.overseas,i)/100:0;
    const gap=c.region?at(c.region.gap,i)/100:0;
    const shift=c.region?(share-c.region.baseline/100)*gap:0;
    const segments=ask.map((a,j)=>{
      const s=c.segments[j], revenue=a.requested*(a.fulfillment??1),before=last[j].revenue;
      const normal=at(s.margin,i);
      const carried=s.carry?(s.carry.high-normal)*at(s.carry.keep,i)/100:0;
      const gross=revenue*((normal+carried)/100+shift)-(a.adjustment??0);
      check(Number.isFinite(revenue)&&Number.isFinite(gross)&&gross<=revenue+1e-8,s.name+' 毛利或收入异常，请核查折旧和毛利率');
      const details={};
      if(s.driver==='cohort'){
        check(!s.pool || a.fulfillment==null || a.fulfillment>=1 || at(s.frequency,i)===1,
          '限产多单客户缺少实际成交户分配，不支持按订单比例推断');
        details.buyers=a.intendedBuyers*(a.fulfillment??1);
      }
      const delivered=a.volume??a.orders;
      if(delivered!=null){
        const units=delivered*(a.fulfillment??1);
        const oldUnits=i?last[j].deliveredUnits:s.baseUnits;
        details.deliveredUnits=units;
        if(oldUnits>0){
          const oldPrice=before/oldUnits;
          const quantityEffect=(units-oldUnits)*oldPrice;
          const priceMixEffect=revenue-units*oldPrice;
          close(quantityEffect+priceMixEffect,revenue-before,s.name+' 量价');
          details.change={quantityEffect,priceMixEffect};
        }
      }
      if(s.carry) details.carriedPoints=carried;
      if(s.inventory) {
        const inv=s.inventory, average=at(inv.average,i);
        const portion=at(inv.affected,i)*at(inv.markdown,i)/10000;
        const lostSales=revenue*portion;
        // 基准毛利已含按参考销量吸收的存量折旧。压力成本只取随销量变化部分。
        const member=pools.find(p=>p.name===s.pool);
        const fixed=member?member.depreciation*(member.need?a.poolUnits/member.need:0):0;
        const variableCost=revenue?Math.max(0,revenue-gross-fixed):0;
        const costSaved=variableCost*portion*at(inv.follow,i)/100;
        details.inventory={average,gmroi:gross/average,days:revenue>gross?365*average/(revenue-gross):null,
          lostSales,costSaved,grossLoss:lostSales-costSaved};
      }
      return {...a,...details,name:s.name,revenue,gross,margin:revenue?gross/revenue*100:null,
        growth:before?(revenue/before-1)*100:null,points:prior?(revenue-before)/prior*100:null};
    });
    for(const p of pools){
      const used=sum(segments.map((s,j)=>c.segments[j].pool!==p.name?0:
        (s.deliveredUnits??s.revenue/at(c.segments[j].pricePerCapacity,i))));
      close(used,p.delivered,p.name+' 各业务实际占用与产能交付');
    }
    const revenue=sum(segments.map(s=>s.revenue)), gross=sum(segments.map(s=>s.gross));
    check(revenue>=0 && revenue<1e15,'合并收入超出范围');
    const growth=prior?(revenue/prior-1)*100:null;
    check(segments.every(s=>[s.buyers,s.volume,s.orders,s.points,s.deliveredUnits].every(v=>v==null||Number.isFinite(v))),
      '业务的量、客户数或贡献超出可计算范围');
    if(prior)close(sum(segments.map(s=>s.points)),growth,'增长贡献');
    const rate=k=>at(c.rates[k]??0,i)/100;
    const expense=Object.fromEntries(['sales','admin','finance','research','surcharge','losses','other'].map(k=>[k,revenue*rate(k)]));
    const pretax=gross-expense.sales-expense.admin-expense.finance-expense.research-expense.surcharge-expense.losses+expense.other;
    const tax=Math.max(0,pretax)*rate('tax'), profit=pretax-tax, net=profit*(1-rate('minority'));
    const capex=revenue*rate('capex')+sum(pools.map(p=>p.investment));
    const da=revenue*rate('da')+sum(pools.map(p=>p.depreciation)), working=(revenue-prior)*rate('working');
    let capital=null;
    if(c.capital) {
      const k=c.capital, lastCapital=output.at(-1)?.capital;
      const opening=lastCapital?.ending??k.opening;
      const operating=pretax+at(k.netInterest,i)-at(k.nonOperating,i);
      const nopat=operating-Math.max(0,operating)*rate('tax');
      const investment=capex-da+working, ending=opening+investment;
      const change=nopat-(lastCapital?.nopat??k.priorNopat);
      const previous=lastCapital?.investment??k.priorInvestment;
      capital={opening,ending,investment,nopat,
        roic:opening>0&&ending>0?200*nopat/(opening+ending):null,
        laggedReturn:previous>0?change*100/previous:null};
    }
    let region=null;
    if(c.region && revenue) {
      const local=gross/revenue-share*gap;
      region={domestic:revenue*(1-share),overseas:revenue*share,domesticMargin:local*100,overseasMargin:(local+gap)*100};
      close(region.domestic*local+region.overseas*(local+gap),gross,'地区毛利');
      check(Math.max(local,local+gap)<=1+1e-10,'地区毛利率超过 100%');
    }
    const quarterRevenue=(c.weights??[25,25,25,25]).map((w,q)=>sum(segments.map((seg,j)=>{
      const pool=pools.find(p=>p.name===c.segments[j].pool);
      return pool ? (pool.need ? seg.requested*pool.quarters[q].delivered/pool.need : 0) : seg.revenue*w/100;
    })));
    close(sum(quarterRevenue),revenue,'季度交付与全年');
    output.push({capital,quarterRevenue,year:c.baseYear+i+1,segments,pools,revenue,growth,gross,margin:revenue?gross/revenue*100:null,
      region,expense,pretax,tax,profit,net,capex,da,working,cash:profit+da-capex-working});
    last=segments;
    prior=revenue;
  }
  return output;
}

// Largest remainders preserve signed column totals when displayed to two decimals.
export function rounded(values,total) {
  close(sum(values),total,'合计');
  const raw=values.map(x=>x*100), units=raw.map(Math.floor);
  const gap=Math.round(total*100)-sum(units);
  check(gap>=0&&gap<=units.length,'尾差分配失败');
  const order=units.map((_,i)=>i).sort((a,b)=>(raw[b]-units[b])-(raw[a]-units[a]));
  for(let i=0;i<gap;i++) units[order[i]]++;
  return units.map(x=>x/100);
}

// Diagnostics are counterfactuals. They never add revenue or asset value to the plan.
export function diagnose(c,mode='plan') {
  const rows=forecast(c,mode);
  const without=(predicate,change)=>{
    const copy=structuredClone(c);
    for(const s of copy.segments) if(predicate(s)) change(s);
    return forecast(copy,mode);
  };
  const noAI=without(s=>s.ai,s=>{delete s.ai;});
  const noPremium=without(s=>s.driver==='market',s=>{s.premium=0;});
  const noConversion=without(s=>s.driver==='cohort',s=>{s.conversion=0;});
  const noCarry=without(s=>s.carry,s=>{delete s.carry;});
  const frozen=mode==='freeze'?rows:forecast(c,'freeze');
  const report={taxPolicy:'不提前确认亏损税盾',notes:[]};
  if(rows.some(r=>!r.revenue))report.notes.push('零收入期毛利率及其后同比、贡献不可算，仍计固定折旧。');
  if(c.interim){
    const h=c.interim, rest=c.baseRevenue-h.ytdRevenue;
    const recentAnnual=h.recentRevenue*12/h.recentMonths;
    report.bridge={
      purpose:'仅基期诊断，后续利润按预测费率独立计算',ttmRevenue:h.ytdRevenue+h.priorAnnual-h.priorYtd,
      remainingMonths:12-h.months,remainingRevenue:rest,
      estimatedGross:h.ytdGross+rest*h.remainingMargin/100,
      estimatedNet:h.ytdNet+rest*h.remainingNetMargin/100,
      recentAnnual, nextVsAnnual:recentAnnual?(rows[0].revenue/recentAnnual-1)*100:null
    };
  }
  let cumulativeCashDelta=0;
  report.customerCases=c.segments.filter(s=>s.unitCase).map(s=>{
    // Follow a single paying customer acquired in forecast year one; do not include later cohorts.
    let survival=1;
    const unit=s.unitCase;
    const periods=rows.map((o,i)=>{
      if(i>0)survival*=at(s.retention,i)/100;
      const pv=survival*at(unit.netContribution,i)/(1+unit.customerDiscount/100)**(i+1);
      return {year:o.year,survivalPct:100*survival,pv};
    });
    const valueBeforeCAC=sum(periods.map(p=>p.pv));
    return {name:s.name,periods,valueBeforeCAC,netValue:valueBeforeCAC-unit.acquisition};
  });
  report.years=rows.map((o,i)=>{
    const prior=i?rows[i-1].revenue:c.baseRevenue;
    const target=!prior||c.targetGrowth===undefined?null:prior*(1+at(c.targetGrowth,i)/100);
    const gap=target===null?null:target-o.revenue;
    // Assume current volume and fulfillment. Do not infer a price for idle business.
    const hurdles=o.segments.map((s,j)=>{
      const input=c.segments[j];
      const price=['project','volume'].includes(input.driver)?at(input.price,i):
        ['customer','cohort'].includes(input.driver)?at(input.ticket,i):null;
      const possible=gap!=null&&s.revenue>0&&price>0&&s.revenue+gap>=0;
      return {name:s.name,requiredUnitPrice:possible?price*(1+gap/s.revenue):null};
    });
    const lost=sum(o.segments.map(s=>s.inventory?.grossLoss??0));
    const stressedPretax=o.pretax-lost;
    const stressedNet=(stressedPretax-Math.max(0,stressedPretax)*at(c.rates.tax,i)/100)*(1-at(c.rates.minority??0,i)/100);
    const priorGross=i?rows[i-1].gross:report.bridge?.estimatedGross;
    cumulativeCashDelta+=o.cash-frozen[i].cash;
    return {year:o.year,target,gap,hurdles,stressedNet,inventoryLoss:lost,
      incrementalGrossMargin:priorGross!=null&&o.revenue>prior?(o.gross-priorGross)/(o.revenue-prior)*100:null,
      unserved:sum(o.segments.map(s=>s.requested-s.revenue)),
      aiRevenue:o.revenue-noAI[i].revenue,premiumRevenue:o.revenue-noPremium[i].revenue,
      conversionRevenue:o.revenue-noConversion[i].revenue,carryProfit:o.net-noCarry[i].net,
      expansionProfit:o.net-frozen[i].net,expansionCash:o.cash-frozen[i].cash,cumulativeCashDelta};
  });
  return report;
}
