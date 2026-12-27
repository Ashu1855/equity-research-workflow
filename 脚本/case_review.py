"""Read-only case review and separate, write-once counterargument records."""
import argparse
import json
from pathlib import Path

from model import check, date, digest, fields, load, note, write

INDUSTRY = ('交易边界', '采购路径', '替代路径', '机会与缺口')
COMPANY = ('基本面', '产品', '竞争', '客户供应链')
FULL = COMPANY + INDUSTRY + ('行业到公司', '公司反查', '筹码适用性')
ROUTES = {
    'industry': INDUSTRY,
    'full': FULL + ('增长', '估值', '海外可比性'),
    'growth': COMPANY + ('行业到公司', '公司反查', '增长'),
    'chips': ('股本与可用日', '持股与交易', '潜在供给', '事件窗口'),
}
CHANNELS = ('公司问答', '券商会议', '产业链交流')


def packet(data):
    fields(data, 'subject asOf sources searches')
    note(data['subject'])
    cutoff = date(data['asOf'])
    sources = set()
    fact = False
    for row in data['sources']:
        fields(row, 'id available kind location claim')
        for key in ('id', 'location', 'claim'):
            note(row[key])
        key = row['id']
        check(key == key.strip() and key not in sources, '来源编号重复或带空格')
        check(date(row['available']) <= cutoff, '资料晚于截止日')
        check(row['kind'] in ('事实', '假设', '推算'), '须区分事实、假设与推算')
        fact |= row['kind'] == '事实'
        sources.add(key)
    check(fact, '没有可核事实，保留探索稿')
    fields(data['searches'], ' '.join(CHANNELS))
    for item in data['searches'].values():
        fields(item, 'date query status impact')
        check(date(item['date']) <= cutoff, '检索晚于截止日')
        check(item['status'] in ('命中', '无命中', '受限', '失败', '限源未查'), '检索状态有误')
        note(item['query'])
        note(item['impact'])
    return sources


def cited(row, keys):
    refs = row['refs']
    check(isinstance(refs, list) and refs and all(k in keys for k in refs), '缺少引用或来源不存在')


def seal(data, opinion):
    keys = packet(data)
    fields(opinion, 'reviewer blind thesis contrary refs')
    check(opinion['blind'] is True, '独审人须先独立判断')
    for key in ('reviewer', 'thesis', 'contrary'):
        note(opinion[key])
    cited(opinion, keys)
    return dict(evidence=digest(data), opinion=opinion, fingerprint=digest([data, opinion]))


def review(data, frozen, case):
    keys = packet(data)
    opinion = frozen['opinion']
    check(frozen == seal(data, opinion), '证据或反方记录改变，须重新独审')
    fields(case, 'author mode scope fingerprint modules resolution conclusion tracking')
    check(case['fingerprint'] == frozen['fingerprint'], '主稿未绑定本次独审')
    note(case['author'])
    check(case['author'].strip().casefold() != opinion['reviewer'].strip().casefold(), '主笔不能自审')
    mode, scope = case['mode'], case['scope']
    check(mode in ('industry', 'full'), '请选择 industry 或 full')
    if mode == 'industry':
        check(scope == 'qualitative', '独立行业不自动建股或估值')
        stages = INDUSTRY
    else:
        check(scope in ('qualitative', 'no-valuation', 'all'), '全面研究范围有误')
        stages = {'qualitative': FULL, 'no-valuation': FULL + ('增长',), 'all': ROUTES['full']}[scope]
    fields(case['modules'], ' '.join(stages))
    for key in stages:
        row = case['modules'][key]
        fields(row, 'finding refs')
        note(row['finding'])
        cited(row, keys)
    resolution = case['resolution']
    fields(resolution, 'status reason refs')
    check(resolution['status'] in ('已解决', '已缩窄'), '关键分歧未解决')
    note(resolution['reason'])
    cited(resolution, keys)
    fields(case['conclusion'], 'finding refs')
    note(case['conclusion']['finding'])
    cited(case['conclusion'], keys)
    check(isinstance(case['tracking'], list) and case['tracking'], '缺少跟踪项')
    for item in case['tracking']:
        fields(item, 'metric upgrade falsify source review action')
        check(date(item['review']) > data['asOf'], '下次复核日须晚于截止日')
        for value in item.values():
            note(value)
    return dict(subject=data['subject'], asOf=data['asOf'], scope=scope, modules=list(stages),
                conclusion=case['conclusion'], tracking=case['tracking'],
                boundary='只查台账结构与引用。需另核原件、独立性和模型，不能据此宣告研究完成。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name, args in [('seal', ['opinion', 'out']), ('check', ['frozen', 'case'])]:
        cmd = sub.add_parser(name)
        cmd.add_argument('packet', type=Path)
        for arg in args:
            cmd.add_argument(arg, type=Path)
    a = parser.parse_args()
    try:
        data = load(a.packet)
        if a.command == 'seal':
            write(a.out, seal(data, load(a.opinion)))
        else:
            print(json.dumps(review(data, load(a.frozen), load(a.case)), ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
