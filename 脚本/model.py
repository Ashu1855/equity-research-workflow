"""Offline scenario and common equity checks. No data retrieval or order execution."""
import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


V2 = Path(__file__).resolve().parent/'model'
MODES = ('plan', 'delay', 'freeze')
SCALES = {'元': 1, '万元': 10_000, '百万元': 1_000_000, '亿元': 100_000_000}
PUBLIC = '公共-v2'


def pack(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()


def digest(x):
    return hashlib.sha256(x if isinstance(x, bytes) else pack(x)).hexdigest()


def parse(data):
    def unique(pairs):
        d = dict(pairs)
        check(len(d) == len(pairs), 'JSON 有重复键，拒绝覆盖前值')
        return d
    x = json.loads(data, object_pairs_hook=unique)
    pack(x)  # also rejects nonfinite numbers, including exponent overflow
    return x


def load(f):
    return parse(Path(f).read_bytes())


def write(f, x):
    data = (json.dumps(x, ensure_ascii=False, allow_nan=False, indent=2)+'\n').encode()
    Path(f).parent.mkdir(parents=True,exist_ok=True)
    with Path(f).open('xb') as out:
        out.write(data)
    print('本地新增', f, 'SHA256', digest(data))


def fields(x, names, optional=''):
    required = set(names.split())
    check(isinstance(x, dict) and required <= x.keys() <= required | set(optional.split()),
          '缺字段或含未支持字段，应提供 '+names+'，可选 '+optional)


def note(x):
    check(isinstance(x, str) and x.strip() and x.strip() not in ('待填','未知','待核','TODO'), '须给出明确依据和口径')


def number(x):
    check(type(x) in (int, float) and math.isfinite(x), '数额必须为有限数字，未知不得填空并继续')
    return x


def equal(a, b, label):
    check(math.isclose(number(a), number(b), rel_tol=1e-10, abs_tol=1e-9), label+'未勾稽')


def date(s):
    check(isinstance(s, str) and datetime.date.fromisoformat(s).isoformat() == s, '日期须为有效 YYYY-MM-DD')
    return s


def version(v):
    check(isinstance(v,str) and re.fullmatch(r'\d{8}-v[1-9]\d*', v), '须用 YYYYMMDD-vN 版号')
    return date(v[:4]+'-'+v[4:6]+'-'+v[6:8])


def engine():
    files = [Path(__file__), V2/'增长.mjs', V2/'测算.mjs', V2/'估值.mjs']
    return dict(version=PUBLIC, sha256={p.name:digest(p.read_text("utf8").encode()) for p in files})


def node(script, data):
    exe = shutil.which('node')
    check(exe, '依赖缺失，须安装 Node.js 20+，不可跳过模型复验')
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('NODE_', 'GIT_'))}
    run = subprocess.run([exe, str(V2/script)], input=pack(data), cwd=V2, env=env,
                         capture_output=True, timeout=30)
    check(run.returncode == 0, '模型未通过 '+run.stderr.decode('utf8', 'replace')[:400])
    return parse(run.stdout)


def growth(c):
    x = node('测算.mjs', c)
    check(c == x['input'], '输入超出 Node 精确表达范围')
    check(date(c['asOf']) <= version(c['version']), '版号早于资料截止日')
    for mode in MODES:
        rows = x['scenarios'][mode]
        check(len(rows) == c['years'], '预测跨度不符')
        previous = c['baseRevenue']
        for i, r in enumerate(rows):
            check(r['year'] == c['baseYear'] + i + 1, '预测年度不连续')
            for key in ('revenue', 'gross'):
                equal(r[key], math.fsum(z[key] for z in r['segments']), '分部合计')
            equal(r['revenue'], math.fsum(r['quarterRevenue']), '季度交付')
            for pool in r['pools']:
                equal(pool['delivered'], math.fsum(min(q['required'], q['ceiling']) for q in pool['quarters']), '产能')
            rates = {k:(v[i] if isinstance(v,list) else v)/100 for k,v in c['rates'].items()}
            sales = r['revenue']
            pretax = r['gross']-sales*(sum(rates[k] for k in ('sales','admin','finance','research','surcharge','losses'))-rates['other'])
            equal(pretax, r['pretax'], '税前利润')
            profit = pretax-max(pretax,0)*rates['tax']
            equal(profit, r['profit'], '合并利润')
            equal(profit*(1-rates['minority']), r['net'], '引擎归属利润')
            investments = sum(p['investment']-p['depreciation'] for p in r['pools'])
            equal(profit+sales*(rates['da']-rates['capex'])-investments-(sales-previous)*rates['working'],
                  r['cash'], '简化现金')
            previous = sales
    return dict(schema='growth-trial-2', engine=engine(), inputHash=digest(x["input"]), **x)


def recheck(trial):
    check(isinstance(trial,dict) and trial.get('schema') == 'growth-trial-2', '请用同一版本复算增长试算')
    check(pack(trial) == pack(growth(trial['input'])), '增长输入、引擎、情景或诊断与独立重算不一致')


def bridge_template(trial, mode):
    check(mode in MODES, '供给情景无效')
    c = trial['input']
    data = {k:c[k] for k in ('company','code','version','demand','scope','baseYear','baseStatus','asOf','unit','currency')}
    rows = []
    for r in trial['scenarios'][mode]:
        rawline = dict(year=r['year'], demand=c['demand'], supply=mode, revenue=r['revenue'],
                       engineNet=r['net'], engineCash=r['cash'])
        rows.append(dict(**rawline, ordinary=None, cfo=None, capex=None, available=None,
                         profitItems=[], companyItems=[], equityItems=[], source=''))
    return dict(**data, supply=mode, trialHash=digest(trial), review='', rows=rows)


def adjustment(items):
    check(isinstance(items,list) and items, '利润、公司现金、普通股现金的差异均须逐项说明，零差也须有据')
    names = set()
    for x in items:
        fields(x, 'item amount source')
        note(x['item'])
        note(x['source'])
        check(x['item'].strip() not in names, '重复桥项')
        names.add(x['item'].strip())
    return math.fsum(number(x['amount']) for x in items)


def reconcile(trial, bridge):
    mode = bridge['supply']
    expected = bridge_template(trial, mode)
    note(bridge['review'])
    check(isinstance(bridge['rows'],list) and len(expected['rows']) == len(bridge['rows']), '现金桥缺年或重年')
    check(pack({**bridge,'review':'','rows':[]}) == pack({**expected,'rows':[]}), '桥表主体、口径、情景或版本不符')
    rows = []
    for rawline, line in zip(expected['rows'], bridge['rows'], strict=True):
        fields(line, ' '.join(rawline))
        for k in ('year','supply','demand','revenue','engineNet','engineCash'):
            check(pack(line[k]) == pack(rawline[k]), '桥表串期、串情景或原值已变 '+k)
        note(line['source'])
        ordinary = line['engineNet'] + adjustment(line['profitItems'])
        equal(ordinary, line['ordinary'], '普通股利润')
        check(number(line['capex']) >= 0, '购建现金填流出正数')
        company = number(line['cfo'])-line['capex']
        equal(line['engineCash']+adjustment(line['companyItems']), company, '公司经营现金减购建')
        equal(company+adjustment(line['equityItems']), line['available'], '普通股现金')
        rows.append({k:line[k] for k in ('year','revenue','ordinary','available','engineCash','engineNet')})
    return rows


def financial(a):
    fields(a,'schema growth version asOf valuationDate shareCapital opening method')
    check(a['schema']=='valuation-input-2', '须从已审增长批次初始化')
    lock = a['growth']
    day = date(a['valuationDate'])
    check(day==str(lock['baseYear'])+'-12-31' and date(lock['asOf'])<=date(a['asOf'])<=day<=version(a['version']),
          '只支持自然年末整年折现，资料不可后见，估值日期不得晚于版号')
    cap = a['shareCapital']
    fields(cap,'date count unit basis additional price currency marketCap source dilutionSource')
    for k in ('source','dilutionSource'):
        note(cap[k])
    check(date(cap['date'])==day==a['asOf'] and cap['currency']==lock['currency']=='CNY',
          '价格、股本、估值及资料日须同为基年末且使用人民币，跨币种须另行适配')
    check(cap['unit']=='股' and all(type(cap[k]) is int and 0<=cap[k]<2**53 for k in ('count','additional'))
          and cap['count']>0 and cap['count']+cap['additional']<2**53,
          '使用可精确表示的原始股数，不能填亿股或百万股')
    check(cap['basis']==('静态同权稀释' if cap['additional'] else '固定普通股'),
          '分母口径矛盾，动态增发、回购及转债须另建模型')
    scale = SCALES[lock['unit']]
    check(number(cap['price'])>0 and number(cap['marketCap'])>0, '须有正的比较价格和外部市值核对')
    equal(cap['count']*cap['price']/scale,cap['marketCap'],'基本股数×股价与同口径总市值')
    opening = a['opening']
    fields(opening,'amount reason')
    note(opening['reason'])
    method = a['method']
    fields(method,'reason applicability discountPct multiples sensitivityPct',
           'firstStableCash perpetualGrowthPct transition parts')
    note(method['reason'])
    check(method['applicability']=='正常化持续经营', '强周期、有限寿命、平台净额及持续亏损需专用适配')
    return dict(shares=(cap['count']+cap['additional'])/scale,price=cap['price'],bridge=number(opening['amount']),
                **{k:v for k,v in method.items() if k not in ('reason','applicability')})


def independent(rows, terms, result):
    """不同语言独立定价，过渡期按几何级数核对，并覆盖每一个压力折现率。"""
    rates = [terms['discountPct'],*terms['sensitivityPct']]
    end = rows[-1]['ordinary']
    price,shares = terms['price'],terms['shares']
    market = price*shares
    for pct,x in zip(rates,[result,*result['stress']],strict=True):
        r = pct/100
        factor = (1+r)**len(rows)
        cash = math.fsum(row['available']/(1+r)**i for i,row in enumerate(rows,1))
        equal(cash,x['explicitPV'],'显性现金现值')
        equal(market,x['marketCap'],'定价市值')
        if rows[0]['ordinary']>0:
            equal(market/rows[0]['ordinary'],x['forwardPE'],'首年普通股PE')
        def verify(z,terminal):
            equal(z['terminal'],terminal,'终值')
            equity = cash+terms['bridge']+terminal/factor
            equal(z['equity'],equity,'普通股价值')
            equal(z['perShare'],equity/shares,'每股价值')
        required = (market-cash-terms['bridge'])*factor
        for pe,item in zip(terms['multiples'],x.get('exitPE',[]),strict=True):
            verify(item,pe*end)
            equal(required/end,x['impliedExitPE'],'反推PE')
            equal(required/pe,item['requiredNet'],'反推普通股利润')
            equal((required+end)/(pe+1),item['requiredWithCash'],'现金联动利润')
        if 'firstStableCash' in terms:
            verify(x['stableDCF'],terms['firstStableCash']*100/(pct-terms['perpetualGrowthPct']))
        if 'parts' in terms:
            p = terms['parts']
            value = sum(i['profit']*i['multiple'] for i in p['items'])-p.get('netDebt',0)-p.get('minorityValue',0)
            verify(x['parts'],value)
        if 'transition' in terms:
            t = terms['transition']
            combos = [(g,n) for g in t['growthPcts'] for n in t['durations']]
            for item,(g,n) in zip(x['transition'],combos,strict=True):
                q = (100+g)/(100+pct)
                phase = end*(1-g/t['incrementalROEPct'])*math.fsum(q**i for i in range(1,n+1))
                stable = t['stableGrowthPct']
                tail = end*q**n*(100+stable)*(1-stable/t['stableROEPct'])/(pct-stable)
                verify(item,phase+tail)


def template(trial, mode):
    c = trial['input']
    day = f"{c['baseYear']}-12-31"
    return dict(bridge=bridge_template(trial, mode), author='', reviewer='', approved=False,
                valuation=dict(schema='valuation-input-2', growth=dict(baseYear=c['baseYear'],
                    currency=c['currency'], unit=c['unit'], asOf=c['asOf']),
                    asOf=day, valuationDate=day, version=c['version'],
                    shareCapital=dict(date=day, count=None, unit='股', basis='固定普通股',
                        additional=0, price=None, currency='CNY', marketCap=None,
                        source='', dilutionSource=''),
                    opening=dict(amount=0, reason=''),
                    method=dict(reason='', applicability='正常化持续经营',
                                discountPct=None, multiples=[], sensitivityPct=[])))


def price(trial, review):
    fields(review, 'bridge author reviewer approved valuation')
    for key in ('author', 'reviewer'):
        note(review[key])
    check(review['author'].strip().casefold() != review['reviewer'].strip().casefold()
          and review['approved'] is True, '须由另一位复核者核准本情景')
    recheck(trial)
    bridge = review['bridge']
    rows = reconcile(trial, bridge)
    a = review['valuation']
    check(pack(a['growth']) == pack(template(trial, bridge['supply'])['valuation']['growth']),
          '估值口径偏离增长输入')
    terms = financial(a)
    output = node('估值.mjs', dict(schema='ordinary-equity-2', rows=rows, terms=terms))
    independent(rows, terms, output)
    return dict(trialHash=digest(trial), reviewHash=digest(review), demand=bridge['demand'],
                supply=bridge['supply'], unit=bridge['unit'], currency='CNY', terms=terms,
                result=output, scope='单情景试算，复核人声明和资料真实性须人工核实')


def matrix(inputs):
    """Compare demand assumptions on a common perimeter and base period."""
    common = ('company', 'code', 'version', 'asOf', 'unit', 'currency', 'scope',
              'baseYear', 'baseRevenue', 'baseStatus', 'years', 'fiscalYearEnd')
    trials = {}
    baseline = {}
    seen = set()
    for item in inputs:
        label = item['demand']
        identity = {key: item[key] for key in common}
        check(not baseline or identity == baseline, '三种需求须同主体、期间、基数和范围')
        baseline = identity
        check(label not in trials, '需求情景重复')
        assumptions = digest({key: item.get(key) for key in
                              ('segments', 'rates', 'pools', 'weights', 'region')})
        check(assumptions not in seen, '不得仅修改需求标签')
        seen.add(assumptions)
        trials[label] = growth(item)
    check(set(trials) == {'压力', '基准', '上行'}, '需要压力、基准和上行三份输入')
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    grid = commands.add_parser('matrix')
    grid.add_argument('inputs', nargs=3, type=Path)
    grid.add_argument('--out', type=Path)
    for name in ('forecast', 'template', 'value'):
        cmd = commands.add_parser(name)
        cmd.add_argument('input', type=Path, help='增长输入 JSON')
        if name == 'template':
            cmd.add_argument('mode', choices=MODES)
        if name == 'value':
            cmd.add_argument('review', type=Path)
        cmd.add_argument('--out', type=Path, help='新建 JSON，默认在终端显示摘要')
    args = parser.parse_args()
    try:
        if args.command == 'matrix':
            trials = matrix(map(load, args.inputs))
            if args.out:
                write(args.out, trials)
            else:
                print(json.dumps({k: {mode: rows[-1]['net'] for mode, rows in t['scenarios'].items()}
                                  for k, t in trials.items()}, ensure_ascii=False, indent=2))
            return
        trial = growth(load(args.input))
        if args.command == 'template':
            result = brief = template(trial, args.mode)
        elif args.command == 'value':
            result = price(trial, load(args.review))
            brief = result['result']
        else:
            result = trial
            brief = {k: [{field: row[field] for field in ('year', 'revenue', 'net', 'cash')}
                         for row in rows] for k, rows in trial['scenarios'].items()}
        if args.out:
            write(args.out, result)
        else:
            print(json.dumps(brief, ensure_ascii=False, allow_nan=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError, OverflowError, AttributeError,
            subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
