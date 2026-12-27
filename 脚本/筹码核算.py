"""筹码分析的口径检查与条件推算。输入只用截止日可见快照。"""
from collections import defaultdict
from statistics import mean
import unicodedata


def identity(row):
    return unicodedata.normalize('NFKC', row.get('名称') or row['主体']).replace(' ', '').casefold()


def ambiguous(rows):
    """显示名称相同、主体键不同的机构，除非均已穿透确认，否则不汇总。"""
    grouped = defaultdict(list)
    for row in rows:
        grouped[identity(row)].append(row)
    return {r['主体'] for group in grouped.values()
            if len({x['主体'] for x in group}) > 1 and not all(x.get('已核身份') is True for x in group)
            for r in group}


def audit_board(row, rows, denom, prev, comparable):
    raw = row['明细']
    treasury = [x for x in raw if x['类别'] == '回购']
    nominal = [x for x in rows.values() if x['类别'] == '名义']
    others = sorted((x['股'] for x in rows.values() if x['类别'] != '名义'), reverse=True)
    conflict = []
    if treasury and row.get('注称剔除回购'):
        conflict.append('注称剔除专户，表内仍列专户')
    tail = min((x['股'] for x in raw), default=None)
    for x in row.get('榜外反例', []):
        if tail and x['股'] > tail and x['主体'] not in rows:
            conflict.append(f"{x['主体']} 另见 {x['股']} 股，高于榜尾，筛选范围待核")
    if row.get('口径异常'):
        conflict.append(row['口径异常'])
    # 名次界限需独立确认筛选规则。专户占位不补造第十人。
    threshold = tail if len(raw) == 10 and row.get('尾数适用') is True else None
    top = sum(x['股'] for x in rows.values())
    ceiling = top+threshold if threshold and len(rows) == 9 and treasury and not conflict else None
    match = None
    if comparable and prev and row.get('可比组') and row['可比组'] == prev['可比组']:
        old = prev['非名义降序股']
        n = min(len(old), len(others))
        if n:
            a, b = sum(old[:n]), sum(others[:n])
            match = dict(席数=n, 上期股=a, 本期股=b, 增减股=b-a, 上期占比=percent(a, prev['分母股']),
                         本期占比=percent(b, denom), 受限=bool(conflict or prev['警示']))
    return dict(原表=raw, 分母股=denom, 警示=conflict, 榜尾股=tail, 条件榜尾股=threshold,
                条件补位上限股=ceiling, 专户列示股=sum(x['股'] for x in treasury) if treasury else None,
                名义列示股=sum(x['股'] for x in nominal) if nominal else None,
                非名义降序股=others, 非名义合计股=sum(others) if others else None,
                非名义占比=percent(sum(others), denom) if others else None,
                可比组=row.get('可比组'), 同席比较=match, 列示占比=percent(top, denom) if rows else None)


def percent(a, b):
    return 100*a/b if b and a is not None else None


def bounds(before, after, label, products):
    """只在同榜、同可比组中约束两端持股。产品报告仅能收紧总持股。"""
    x, y = before[label], after[label]
    if not x or not y or not x['可比组'] or x['可比组'] != y['可比组']:
        return []
    result = []
    def interval(q, board, key):
        item = board['逐户'].get(key)
        inst = q['机构']['主体'].get(key)
        if inst and (inst['待核'] or inst['类别'] not in products):
            return None
        if item:
            if item.get('身份待核') or item['类别'] not in products:
                return None
            return [item['股'], item['股'], '榜内']
        t = board['条件榜尾股']
        if inst and not inst['仅见流通']:
            value = inst['可识别股']
            if label == '普通':
                return [value, value, '同日总量'] if not t or value <= t else None
            if value is not None:
                return [0, min(t, value) if t else value, '总量约束流通']
        if t:
            low = inst['可识别股'] if inst and label == '普通' else 0
            if low <= t:
                return [low, t, '同筛选范围榜尾']
    for key in sorted(set(before['机构']['主体']) | set(after['机构']['主体'])):
        i, j = interval(before, x, key), interval(after, y, key)
        if i and j and not (i[2] == j[2] == '同筛选范围榜尾'):
            result.append(dict(榜=label, 主体=key, 前期=before['期末'], 后期=after['期末'],
                               前界=i, 后界=j, 变化下界股=j[0]-i[1], 变化上界股=j[1]-i[0],
                               受限=bool(x['警示'] or y['警示'] or i[2] != '榜内' or j[2] != '榜内')))
    return result


def paired(daily, out):
    """同末日、同一组有效日期。分位含当日，N 日变动另需 T-N。"""
    data = {x['日期']: x for x in out}
    end = next((i for i in range(len(daily)-1, -1, -1)
                if data.get(daily[i]['日期'], {}).get('融资余额元') is not None), None)
    if end is None:
        return []
    seq = [data.get(b['日期'], {}) for b in daily[:end+1]]
    last = seq[-1]
    result = []
    for n in dict.fromkeys([5, 20, 60, 252, len(seq)]):
        window = seq[-n:]
        joint = [r for r in window if r.get('余额占流通百分比') is not None]
        def rank(k, sample):
            if last.get(k) is not None and sample:
                return percent(sum(x[k] <= last[k] for x in sample), len(sample))
        bal = [r for r in window if r.get('融资余额元') is not None]
        paired_end = last.get('余额占流通百分比') is not None
        row = dict(窗=n, 实有日数=len(window), 起=daily[max(0, end-n+1)]['日期'], 止=last['日期'],
                   余额样本=len(bal), 全窗余额分位=rank('融资余额元', bal), 同样本数=len(joint),
                   首个同日=joint[0]['日期'] if joint else None,
                   同样本余额分位=rank('融资余额元', joint) if paired_end else None,
                   同样本占比分位=rank('余额占流通百分比', joint), 分解=None,
                   基日=daily[end-n]['日期'] if end >= n else None)
        if end >= n:
            prev = seq[end-n]
            if paired_end and prev.get('余额占流通百分比') is not None:
                # 依次只替换余额、未复权价格、无限售股。单位均为百分点。
                a = prev['余额占流通百分比']
                b = percent(last['融资余额元'], prev['流通市值元'])
                c = percent(last['融资余额元'], daily[end]['收元'] * daily[end-n]['股本依据']['无限售股'])
                d = last['余额占流通百分比']
                row['分解'] = dict(余额变化元=last['融资余额元']-prev['融资余额元'],
                                 期初百分比=a, 期末百分比=d, 余额效应=b-a, 价格效应=c-b,
                                 股本效应=d-c, 净变化=d-a)
        result.append(row)
    return result


def benchmark(data, chain, benchmark_rows):
    data.update(基准=None, 基准收益百分比=None, 相对百分点=None, 基准缺口=None)
    if data['收益百分比'] is None:
        data['基准缺口'] = '个股窗口不完整'
        return
    r = [benchmark_rows.get(x['日期']) for x in chain]
    if not all(r) or len({(x['名称'], x['批次']) for x in r}) != 1:
        data['基准缺口'] = '基准缺日或混批'
        return
    p = 100*(r[-1]['收元']/r[0]['收元']-1)
    data.update(基准=r[0]['名称'], 基准收益百分比=p, 相对百分点=data['收益百分比']-p)


def volume_reference(daily):
    result = []
    for n in (5, 20, 60, 120, 250):
        rows = daily[-n:]
        ok = [x for x in rows if x.get('成交股')]
        full = len(ok) == n
        result.append(dict(窗=n, 样本=len(ok), 起=rows[0]['日期'] if rows else None,
                           止=rows[-1]['日期'] if rows else None,
                           日均股=mean(x['成交股'] for x in ok) if full else None,
                           日均元=mean(x['成交元'] for x in ok) if full else None,
                           区间均价元=sum(x['成交元'] for x in ok)/sum(x['成交股'] for x in ok) if full else None))
    return result
