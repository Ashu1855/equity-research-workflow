"""个股筹码结构 V1.1。仅计算已提供的私有快照，不联网，不写研究库。"""
import argparse
from bisect import bisect_left
from collections import defaultdict
from datetime import date
import json
import math
from pathlib import Path
import re
from statistics import mean

import 筹码核算 as calc


KEYS = {'基准': ('日期',), '总股快照': ('日期',), '临时榜': ('日期', '榜'),
        '压力假设': ('批次',), '汇总核对': ('日期', '批次'), '日线': ('日期',), '股本': ('日期',), '稳定': ('主体', '日期'),
        '户数': ('日期',), '名单': ('日期', '榜'), '基金': ('日期', '主体', '份额'),
        '两融': ('日期',), '事项': ('批次',), '公告': ('编号',)}
BOARDS = ('普通', '流通')
PRODUCTS = ('主动基金', 'ETF', '其他机构')
CLASSES = PRODUCTS + ('一般法人', '自然人', '名义', '回购', '未定')
BUY = ('增持', '回购')
SELL = ('解禁', '减持')
DAYS = (5, 20, 60)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def iso(value):
    require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value,
            f'需 YYYY-MM-DD 日期 {value}')
    return value


def number(x, integer=False, positive=False):
    require(type(x) in ((int,) if integer else (int, float)) and math.isfinite(x)
            and (x > 0 if positive else x >= 0), f'数量、金额或单位不合法 {x}')
    return x


def pct(a, b):
    return None if a is None or not b else 100 * a / b


def change(a, b):
    return None if a is None or b is None else a - b


def ref(row):
    return {k: row[k] for k in ('日期', '披露', '可用', '采集', '来源', '说明') if k in row} if row else None


def seen(row):
    return max(row['可用'], row.get('采集', row['可用']))


def merge(parts, target, cutoff):
    """冻结截面。日历为独立市场开市日集合，证券停牌由日线明确标记。"""
    base = parts[0]
    iso(cutoff)
    listed = iso(base['上市'])
    require(re.fullmatch('[0-9]{6}', base['代码']) and target in (base['代码'], base['名称'])
            and base['名称'].strip(), '只接受唯一匹配的六位代码或公司简称')
    cal, cache = set(), {k: {} for k in KEYS}
    for p in parts:
        require(all(p[k] == base[k] for k in ('代码', '名称', '上市')), '增量标的不一致')
        require(not set(p).difference(KEYS, ('代码', '名称', '上市', '交易日', '日历来源')),
                '存在未知表或不支持的输入版本')
        if p.get('交易日'):
            require(p['日历来源'].strip(), '缺交易日历出处')
            cal.update(iso(d) for d in p['交易日'] if listed <= iso(d) <= cutoff)
        for table, keys in KEYS.items():
            for row in p.get(table, []):
                d, k = iso(row['日期']), iso(row['可用'])
                if row.get('披露') is not None:
                    require(iso(row['披露']) <= k, '可用早于披露')
                if '采集' in row:
                    iso(row['采集'])
                if seen(row) > cutoff or d > cutoff:
                    continue
                if table not in ('股本', '事项') and d < listed:
                    continue
                require(row['来源'].strip() and (table == '股本' or k >= d),
                        f'{table} 来源为空或可用日早于日期 {d}')
                key = tuple(row[x] for x in keys)
                require(all(key), f'{table} 缺业务键')
                # 事项用执行截至日排序，迟到的旧快照不能覆盖更新进度。
                version = (d if table == '事项' else '', k, seen(row))
                prev = cache[table].get((key, version))
                require(prev is None or prev == row, f'{table} 同版本冲突 {key}')
                cache[table][key, version] = row
    db = {}
    for table, history in cache.items():
        latest = {}
        for (key, version), row in sorted(history.items()):
            # 日分母和稳定持股还要按当日截面取版本。后发更正不能抹掉旧版。
            latest[(key, version) if table in ('股本', '稳定') else key] = row
        db[table] = list(latest.values())
    db['事项历史'] = [r for _,r in sorted(cache['事项'].items())]
    db['交易日'] = sorted(cal)
    db['日历来源'] = sorted(set(p['日历来源'] for p in parts if p.get('交易日')))
    db['截止'] = cutoff
    return db


def capital(db):
    for r in db['股本']:
        require(iso(r['有效至']) >= r['日期'], '股本区间倒置')
        require(number(r['总股'], True, True) == number(r['无限售股'], True)
                + number(r['限售股'], True), '只支持同一股类且股本勾稽的输入')
    for r in db['临时榜']:
        require(r['榜'] in BOARDS, '临时榜仅收普通或流通')
    for r in db['稳定']:
        require(r['类别'] in ('回购', '控股', '战略') and iso(r['有效至']) >= r['日期']
                and r['主体'].strip() and number(r['至少股'], True) <= number(r['至多股'], True)
                <= number(r['无限售股'], True), '仅扣已核实且互斥的无限售部分')

    def lookup(d, asof):
        rows = [r for r in db['股本'] if r['日期'] <= d and seen(r) <= asof]
        if rows and rows[-1]['有效至'] >= d:
            return rows[-1]
    return lookup


def market(db, cap):
    bars = {r['日期']: r for r in db['日线']}
    require(set(bars).issubset(db['交易日']), '日线与交易日历不符')
    daily, suspended = [], []
    for d in db['交易日']:
        b = bars.get(d)
        if b and b.get('停牌') is True:
            require(not any(b.get(k) for k in ('成交股', '成交元')), '停牌量额冲突')
            suspended.append(d)
            continue
        if not b:
            daily.append(dict(日期=d, 缺日=True))
            continue
        require(not ({'复权成交股', '复权量', '复权成交元'} & b.keys()), '复权量额不得进入日线')
        require(b['量额口径'] == '未复权股元', '禁止复权量、手或万元')
        v, a = number(b['成交股'], True, True), number(b['成交元'], positive=True)
        c = number(b['收元'], positive=True)
        lo, hi = number(b['低元'], positive=True), number(b['高元'], positive=True)
        require(lo <= c <= hi and lo*v - 0.005 <= a <= hi*v + 0.005, f'{d} 均价或收盘越界，核单位')
        if b.get('复收元') is not None:
            number(b['复收元'], positive=True)
            require(b['复权批次'].strip(), '缺复权批次')
        # 交易日分母仅用当日已可使用的股本，不以今天的快照回填。
        r = cap(d, d)
        f = r['无限售股'] if r else None
        stable = {s['主体']: s for s in db['稳定'] if s['日期'] <= d and seen(s) <= d}
        stable = [s for s in stable.values() if s['有效至'] >= d]
        low = high = None
        require(not calc.ambiguous(stable), '同名稳定主体未核清')
        require(len({s.get('互斥键', s['主体']) for s in stable}) == len(stable)
                and not any(s.get('身份待核') for s in stable), '稳定主体重叠或身份待核')
        if f and stable:
            low = f - sum(s['至多股'] for s in stable)
            high = f - sum(s['至少股'] for s in stable)
            require(low >= 0, '稳定扣减超过无限售股，核对交叉持股')
        daily.append(dict(**b, 成交均价元=a/v, 股本依据=r, 换手百分比=pct(v, f),
                          流通市值元=c*f if f else None, 稳定依据=stable,
                          活跃下限股=low, 活跃上限股=high, 活跃换手下限百分比=pct(v, high),
                          活跃换手上限百分比=pct(v, low)))
    return daily, suspended


def adjacent(d, previous):
    if not previous:
        return False
    a, b = date.fromisoformat(d), date.fromisoformat(previous)
    return a.year*12 + a.month - b.year*12 - b.month == 3


def board(row, denom, prev, comparable):
    if not row:
        return None
    clean, raw = {}, row['明细']
    for r in raw:
        number(r['股'], True, True)
        require(r['类别'] in CLASSES and r['主体'].strip() and r['名称'].strip()
                and r['主体'] not in clean, '逐行核定主体，不能以同名、并列名次合并或重复计数')
        clean[r['主体']] = r
    rows = {i: item for i, item in clean.items() if item['类别'] != '回购'}
    total = sum(r['股'] for r in rows.values())
    require(denom is None or total <= denom, '持股量大于对应股本')
    audit = calc.audit_board(row, rows, denom, prev, comparable)
    valid = len(rows) == 10 and row['完整'] is True and not audit['警示']
    ratio = pct(total, denom) if valid else None
    compare = bool(comparable and valid and prev and prev['可比名单'] and audit['可比组'] == prev['可比组'])
    old = prev['逐户'] if compare else {}
    delta = change(ratio, prev['占比百分比']) if compare else None
    # 上下榜只在同一张榜内计算。不同口径的数量绝不作差。
    movements = {}
    if compare:
        for i in sorted(rows.keys() | old.keys()):
            now, then = rows.get(i), old.get(i)
            if (now and then and now['类别'] != then['类别']) or (now or then)['类别'] not in PRODUCTS or any(
                    x and x.get('身份待核') for x in (now, then)):
                continue
            movements[i] = (dict(状态='连续上榜', 变化股=now['股'] - then['股']) if now and then
                            else dict(状态='新上榜' if now else '本期未上榜', 变化股=None))
    return dict(**audit, 依据=ref(row), 原列股=sum(x['股'] for x in raw), 剔除后人数=len(rows),
                剔除后股=total, 可比名单=valid, 占比百分比=ratio, 较上季百分点=delta,
                逐户=rows, 可比上季=compare, 机构榜变动=movements if compare else None)


def institutions(boards, funds):
    grouped = defaultdict(list)
    for label, b in boards.items():
        if b:
            for i, x in b['逐户'].items():
                if x['类别'] not in ('自然人', '未定'):
                    grouped[i].append((label, x, b['依据']))
    for x in funds:
        require(x['类别'] in PRODUCTS and number(x['股'], True, True), '只接收组合级持股')
        grouped[x['主体']].append(('基金', x, ref(x)))
    blocked = calc.ambiguous(x for b in boards.values() if b for x in b['逐户'].values())
    blocked |= calc.ambiguous(x for hits in grouped.values() for _, x, _ in hits)
    all_types = defaultdict(set)
    for board in boards.values():
        if board:
            for key, item in board['逐户'].items():
                all_types[key].add(item['类别'])
    merged, sums = {}, {}
    for i, hits in grouped.items():
        classes = all_types[i] | {x['类别'] for _, x, _ in hits}
        qty = {x['股'] for k, x, _ in hits if k != '流通'}
        free = {x['股'] for k, x, _ in hits if k == '流通'}
        kind = next(iter(classes)) if len(classes) == 1 else '未定'
        conflict = (i in blocked or kind == '未定' or len(qty) > 1 or
                    (qty and free and max(free) > min(qty)) or
                    any(x.get('身份待核') for _, x, _ in hits))
        value = None if conflict else next(iter(qty or free))
        merged[i] = dict(类别=kind, 可识别股=value, 仅见流通=not qty, 待核=bool(conflict),
                         证据=[dict(表=k, 股=x['股'], 依据=s) for k, x, s in hits])
        if value is not None and kind in PRODUCTS:
            sums[kind] = sums.get(kind, 0) + value
    return dict(主体=merged, 分组已见股=sums, 机构已见股=sum(sums.values()) if sums else None)


def ownership(db, cap):
    homes = {r['日期']: r for r in db['户数']}
    lists, funds = {}, defaultdict(list)
    for r in db['名单']:
        require(r['榜'] in BOARDS, '名单仅收定期报告两榜')
        lists[r['日期'], r['榜']] = r
    for r in db['基金']:
        funds[r['日期']].append(r)
    snapshots = {z['日期']: z for z in db['总股快照']}
    result, prev = [], {}
    for d in sorted(set(homes) | {k[0] for k in lists} | funds.keys()):
        require(d[5:] in ('03-31', '06-30', '09-30', '12-31'), '仅接收季末持股，临时榜单另核')
        r = cap(d, db['截止'])
        total, free = (r['总股'], r['无限售股']) if r else (None, None)
        snapshot = snapshots.get(d)
        if snapshot:
            number(snapshot['总股'], True, True)
            require(not r or total == snapshot['总股'], '总股快照与股本记录冲突')
            total = snapshot['总股']
        n = number(homes[d]['户'], True, True) if d in homes else None
        compare = adjacent(d, prev.get('期末'))
        last = prev.get('户') if compare else None
        boards = {k: board(lists.get((d, k)), total if k == '普通' else free,
                           prev.get(k), compare) for k in BOARDS}
        inst = institutions(boards, funds[d])
        for label, board_row in boards.items():
            if board_row and board_row['机构榜变动']:
                blocked = {i for source in (inst, prev['机构']) for i,x in source['主体'].items() if x['待核']}
                for i in blocked:
                    board_row['机构榜变动'].pop(i, None)
        old = prev
        prev = dict(期末=d, 总股依据=snapshot or r, 户=n, 户数依据=ref(homes.get(d)), 股本依据=r,
                    户数变化=change(n, last), 户数变化百分比=pct(change(n, last), last),
                    户均股=total/n if total and n else None, **boards,
                    机构=inst)
        prev['条件变动'] = [v for k in BOARDS if compare for v in calc.bounds(old, prev, k, PRODUCTS)]
        result.append(prev)
    return result


def temporary(db, qs, cap):
    result = []
    for d in sorted({r['日期'] for r in db['临时榜']}):
        prior = next((q for q in reversed(qs) if q['期末'] < d), {})
        capital_row = cap(d, db['截止'])
        boards = {}
        for k, field in zip(BOARDS, ('总股', '无限售股')):
            row = next((r for r in db['临时榜'] if r['日期'] == d and r['榜'] == k), None)
            boards[k] = board(row, capital_row[field] if capital_row else None, prior.get(k), False)
            if row and prior.get(k):
                match = calc.audit_board(row, boards[k]['逐户'], boards[k]['分母股'], prior[k], True)
                boards[k]['同席比较'] = match['同席比较']
                if boards[k]['同席比较']:
                    boards[k]['同席比较']['受限'] = True
        temp = dict(期末=d, **boards, 机构=institutions(boards, []), 股本依据=capital_row)
        temp['条件变动'] = [v for k in BOARDS if prior for v in calc.bounds(prior, temp, k, PRODUCTS)]
        result.append(temp)
    return result


def average(rows, n, field):
    if len(rows) >= n and all(r.get(field) is not None for r in rows[-n:]):
        return mean(r[field] for r in rows[-n:])


def financing(db, daily):
    rows = {r['日期']: r for r in db['两融']}
    require(set(rows).issubset(db['交易日']), '两融日期不在市场日历')
    out, gaps, hist = [], [], defaultdict(list)
    for idx, b in enumerate(daily):
        d = b['日期']
        row = rows.get(d)
        if not row:
            gaps.append(d)
            continue
        bal, buy = row.get('融资余额元'), row.get('融资买入元')
        row = dict(row, 融资余额元=bal, 融资买入元=buy)
        for x in (bal, buy):
            if x is not None:
                number(x)
        if bal is None or buy is None:
            gaps.append(d)
        adv = average(daily[max(idx-19, 0):idx+1], 20, '成交元')
        mv = b.get('流通市值元')
        item = dict(**row, 流通市值元=mv, 成交元=b.get('成交元'), 日均成交元20=adv,
                    余额占流通百分比=pct(bal, mv), 买入占成交百分比=pct(buy, b.get('成交元')),
                    等额天数=bal/adv if adv and bal is not None else None)
        stats = {}
        for k in ('融资余额元', '余额占流通百分比', '买入占成交百分比', '等额天数'):
            x = item[k]
            if x is not None:
                hist[k].append(x)
            sample = hist[k]
            stats[k] = dict(样本=len(sample), 分位百分比=pct(sum(y <= x for y in sample),
                          len(sample)) if x is not None else None)
        item['历史'] = stats
        out.append(item)
    return dict(逐日=out, 同窗=calc.paired(daily, out), 缺报或不全=gaps, 末次有余额=next(
        (r['日期'] for r in reversed(out) if r.get('融资余额元') is not None), None))


def events(db, daily, rates):
    cut = date.fromisoformat(db['截止'])
    try:
        stop = cut.replace(year=cut.year+1)
    except ValueError:
        stop = cut.replace(year=cut.year+1, day=28)
    adv = {u: average(daily, 20, '成交'+u) for u in ('股', '元')}
    result = []
    for r in db['事项']:
        kind, status, unit = r['类别'], r['状态'], r['单位']
        require(kind in BUY + SELL + ('融资', '转股', '行权') and unit in adv
                and status in ('计划', '进行', '条件', '待定', '完成', '终止', '届满'), '事项字段无效')
        start, end = r.get('起'), r.get('止')
        if start:
            iso(start)
        if end:
            iso(end)
            require(not start or start <= end, '事项区间倒置')
        ceiling, floor, done = r.get('上限'), r.get('下限'), r.get('累计')
        for x in (ceiling, floor, done):
            if x is not None:
                number(x, unit == '股')
        require(ceiling is None or floor is None or floor <= ceiling, '下限超过上限')
        excess = done-ceiling if ceiling is not None and done is not None and done > ceiling else None
        require(not excess or r.get('超限依据', '').strip(), '超计划须给原件定位')
        closed = status in ('完成', '终止', '届满') or (end and end <= db['截止'])
        if closed or (start and start > stop.isoformat()):
            scope = '已结束' if closed else '窗外'
        elif not start or not end or status == '待定':
            scope = '日期或方案待核'
        else:
            scope = '窗内有交集'
        def rest(x):
            if done is not None and x is not None and not closed and not excess:
                return max(0, x-done)
        maximum = rest(ceiling)
        cases = []
        # 转股、发行和行权必须另外证明可售，且不可同时再列同一批解禁。
        sell = kind in SELL or (kind not in BUY and r.get('已核可售') is True and unit == '股')
        if scope == '窗内有交集' and maximum is not None and (sell or kind in BUY):
            for fraction in ((0.25, 0.5, 1) if sell else (1,)):
                for participation in rates:
                    cases.append(dict(执行比例=fraction, 日参与率=participation,
                                      规模=maximum*fraction, 消化天数=maximum*fraction /
                                      (adv[unit]*participation) if adv[unit] else None))
        result.append(dict(**r, 超计划=excess, 范围=scope, 距下限=rest(floor), 距上限=maximum,
                           方向='潜在卖出' if sell else '买入' if kind in BUY else '仅跟踪',
                           情景=cases))
    used = [x.get('互斥键', x['批次']) for x in result if x['情景']]
    require(len(set(used)) == len(used), '重复可售批次')
    for h in db['压力假设']:
        require(h['单位'] in adv and h['说明'].strip() and number(h['规模'], h['单位']=='股', True),
                '独立压力假设须注明依据和规模')
    return dict(截止次日起至=stop.isoformat(), 日均成交20=adv, 逐批=result, 参与率=rates,
                独立压力=db['压力假设'], 日均样本=sum(bool(z.get('成交股')) for z in daily[-20:]))


def reactions(db, daily, suspended):
    days = [b['日期'] for b in daily]
    targets, context = [], []
    bench = {r['日期']:r for r in db['基准']}
    for r in bench.values():
        require(r['名称'].strip() and r['批次'].strip() and number(r['收元'], positive=True), '基准缺口径')
    for row in db['公告']:
        when, d = row['时段'], row['日期']
        require(when in ('已核盘前', '盘中', '盘后', '仅日期'), '公告时段无效')
        require(type(row['基本面']) is bool, '基本面须为布尔值')
        # 事件零点由公开时点决定，资料入库延迟只影响本次能否使用该事件。
        index = bisect_left(days, d)
        if index < len(days) and days[index] == d and when != '已核盘前':
            index += 1
        if not db['交易日'] or d < db['交易日'][0]:
            continue
        context.append((index, row['编号']))
        if row['基本面'] is True:
            targets.append((index, row))
    result = []
    for i, row in targets:
        for n in DAYS:
            pre, post = daily[max(i-n, 0):i], daily[i:i+n]
            data = dict(**row, 窗=n, 首反应日=days[i] if i < len(days) else None,
                        前已有日=len(pre), 后已有日=len(post))
            for label, span, j in [('前', pre, i-n-1), ('后', post, i-1)]:
                base = daily[j] if j >= 0 else None
                full = len(span) == n and not any(b.get('缺日') for b in span)
                chain = [base, *span] if base else []
                ready = (full and chain and all(b.get('复收元') for b in chain)
                         and len({b['复权批次'] for b in chain}) == 1)
                issues = []
                if not full:
                    issues.append('缺交易日或窗口未满')
                if not base or base.get('缺日'):
                    issues.append('缺基准收盘')
                if full and base and not ready:
                    issues.append('复权价缺失或跨批次')
                data[label] = dict(起=span[0]['日期'] if span else None, 止=span[-1]['日期'] if span else None,
                                  缺口=issues, 基日=base['日期'] if base else None,
                                  收益百分比=100*(span[-1]['复收元']/base['复收元']-1) if ready else None,
                                  日均股=average(span, n, '成交股'), 日均元=average(span, n, '成交元'))
                block = data[label]
                block['有效日'] = sum(not x.get('缺日') for x in span)
                block['最晚可用'] = max([seen(row), *[seen(x) for x in chain if x.get('可用')]])
                block['均价元'] = block['日均元']/block['日均股'] if block['日均股'] else None
                block['交叠'] = sorted(k for j2, k in context if j+1 <= j2 < min(j+1+n, len(days))
                                      and k != row['编号'])
                calc.benchmark(block, chain, bench)
                if block['基准']:
                    block['最晚可用'] = max(block['最晚可用'], *(seen(bench[x['日期']]) for x in chain))
            for unit in ('股', '元'):
                a, b = (data[k]['日均'+unit] for k in ('前', '后'))
                data['后前倍数'+unit] = b/a if a and b else None
            data['重叠公告'] = sorted(k for j, k in context if i-n <= j < min(i+n, len(days))
                                      and k != row['编号'])
            data['窗内停牌'] = [s for s in suspended if (data['前']['基日'] or data['前']['起'] or row['日期']) <= s
                              <= (data['后']['止'] or db['截止'])]
            result.append(data)
    return result


def analyze(parts, target, cutoff, rates=(0.1, 0.2, 0.05)):
    require(rates and all(number(x, positive=True) <= 1 for x in rates), '参与率取 (0,1]')
    rates = list(dict.fromkeys(rates))
    db = merge(parts, target, cutoff)
    cap = capital(db)
    daily, stops = market(db, cap)
    ownerships = ownership(db, cap)
    financing_rows = financing(db, daily)
    actions = events(db, daily, rates)
    windows = reactions(db, daily, stops)
    return dict(方法='个股筹码结构分析 V1.1', 代码=parts[0]['代码'], 名称=parts[0]['名称'],
                资料截止=cutoff, 上市=parts[0]['上市'], 日历来源=db['日历来源'],
                交易日数=len(db['交易日']), 停牌=stops, 缺日线=[r['日期'] for r in daily if r.get('缺日')],
                缺分母日数=sum(not r.get('股本依据') for r in daily),
                缺表=[k for k in KEYS if not db[k]], 截止股本=cap(cutoff, cutoff),
                股本记录=db['股本'], 稳定记录=db['稳定'],
                覆盖={k:dict(行=len(db[k]), 首日=min((r['日期'] for r in db[k]), default=None),
                           末日=max((r['日期'] for r in db[k]), default=None),
                           最晚可用=max((seen(r) for r in db[k]), default=None)) for k in KEYS},
                成交参照=calc.volume_reference(daily), 临时=temporary(db, ownerships, cap),
                汇总核对=db['汇总核对'], 基准=db['基准'],
                日线=daily, 季度=ownerships, 两融=financing_rows, 事项=actions,
                事项披露=[r for r in db['事项历史']], 反应=windows, 公告索引={r['编号']: r for r in db['公告']},
                边界='空值为缺证或不适用。活跃盘和执行均为情景，已见机构非全量，上下榜不等于买卖。'
                     '公告窗口为同期表现，非因果。成交均价不代表存量成本。')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('标的', help='六位代码或准确简称')
    p.add_argument('--截止', required=True, help='YYYY-MM-DD，东八区日终')
    p.add_argument('--输入', type=Path, required=True)
    p.add_argument('--增量', type=Path, action='append', default=[])
    p.add_argument('--参与率', type=float, action='append', help='可重复指定 0 到 1 之间的参与率')
    p.add_argument('--摘要', action='store_true', help='仅显示覆盖范围、缺表和成交参照')
    p.add_argument('--输出', type=Path, help='新建仓外私有 JSON，省略则写标准输出')
    a = p.parse_args()
    try:
        parts = [json.loads(f.read_text(encoding='utf-8-sig')) for f in [a.输入, *a.增量]]
        data = analyze(parts, a.标的, a.截止, a.参与率 or (0.1, 0.2, 0.05))
        if a.摘要:
            data = {k: data[k] for k in ('代码', '名称', '资料截止', '交易日数', '缺日线',
                                         '缺分母日数', '缺表', '成交参照', '边界')}
        text = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
        if a.输出:
            out = a.输出.resolve()
            require(not out.is_relative_to(Path(__file__).resolve().parents[1])
                    and not any((d/'.git').exists() for d in out.parents), '私有结果请放仓外')
            with out.open('x', encoding='utf-8') as f:
                f.write(text+'\n')
        else:
            print(text)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        p.error(f'请核输入及路径，已停止。{e}')


if __name__ == '__main__':
    main()
