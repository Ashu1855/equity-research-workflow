"""完全虚构。运行本文件可在标准输出生成演示输入。"""
import json
from copy import deepcopy
from datetime import date, timedelta
import unittest

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '脚本'))
from 筹码分析 import analyze


def row(d, **kw):
    return dict(日期=d, 可用=d, 来源='虚构样例', **kw)


def person(i, qty, kind='主动基金'):
    return dict(主体=i, 名称=i, 类别=kind, 股=qty)


def example():
    ds = [(date(2024, 1, 2)+timedelta(days=n)).isoformat() for n in range(170)]
    ds = [d for d in ds if date.fromisoformat(d).weekday() < 5]
    first = ds[0]
    return dict(代码='000000', 名称='虚构样本', 上市='2023-01-01', 交易日=ds, 日历来源='虚构工作日',
                股本=[row('2023-12-31', 总股=10000, 无限售股=8000, 限售股=2000, 有效至=ds[-1])],
                稳定=[row(first, 主体='甲', 类别='控股', 无限售股=2000, 至少股=1000, 至多股=2000,
                        有效至=ds[-1])],
                日线=[row(d, 收元=10, 高元=11, 低元=9, 成交股=100, 成交元=1000, 量额口径='未复权股元',
                        复权批次='固定锚', 复收元=10 if n<61 else 11) for n,d in enumerate(ds)],
                户数=[row('2023-12-31', 户=100), row('2024-03-31', 户=120)],
                名单=[row(d, 榜=k, 完整=True, 明细=[person(str(i),100+i) for i in range(10)])
                    for d in ('2023-12-31','2024-03-31') for k in ('普通','流通')],
                基金=[row('2024-03-31', 主体='1', 股=101, 类别='主动基金', 份额=x) for x in ('A','C')],
                两融=[row(d, 融资余额元=500, 融资买入元=100) for d in ds[:-1]],
                事项=[row(ds[50], 批次='一期', 类别='解禁', 状态='条件', 起='2024-09-01', 止='2024-09-01',
                        单位='股', 上限=3000, 累计=0)],
                公告=[row(ds[60], 时段='盘后', 基本面=True, 编号='A')])


class TestChips(unittest.TestCase):
    def setUp(self):
        self.a = example()
        self.ds = self.a['交易日']
        self.inc = {k:self.a[k] for k in ('代码','名称','上市')}

    def run_case(self, cutoff='2024-06-30'):
        return analyze([self.a, self.inc], '000000', cutoff)

    def test_cli_identity_dates_and_increment(self):
        self.assertEqual(self.run_case(), analyze([self.a], '虚构样本', '2024-06-30'))
        self.inc['日线'] = deepcopy(self.a['日线'][-5:])
        self.assertEqual(len(self.run_case()['日线']), len(self.ds))
        self.inc['日线'][-1]['成交股'] = 99
        with self.assertRaises(ValueError):
            self.run_case()
        self.inc['日线'][-1]['可用'] = '2024-06-30'
        self.assertEqual(self.run_case()['日线'][-1]['成交股'], 99)
        self.assertEqual(self.run_case('2024-06-29')['日线'][-1]['成交股'], 100)
        self.inc['代码'] = '100000'
        with self.assertRaises(ValueError):
            self.run_case()

    def test_recent_disclosure_not_backfilled(self):
        self.a['户数'][1]['可用']='2024-04-02'
        for r in self.a['名单'][-2:]+self.a['基金']:
            r['可用']='2024-04-10'
        self.a['名单'][-1]['采集']='2024-04-12'
        q = self.run_case('2024-04-03')['季度'][-1]
        self.assertEqual((q['户数变化'], q['普通'], q['机构']['机构已见股']), (20,None,None))
        self.assertIsNone(self.run_case('2024-04-10')['季度'][-1]['流通'])
        self.assertIsNotNone(self.run_case('2024-04-12')['季度'][-1]['流通'])

    def test_no_pre_ipo_trend(self):
        self.a['上市']=self.inc['上市']=self.ds[0]
        result = self.run_case()['季度']
        self.assertEqual(len(result),1)
        self.assertIsNone(result[0]['户数变化百分比'])
        self.assertIsNone(result[0]['普通']['较上季百分点'])

    def test_bounded_float_revision_and_single_deduction(self):
        self.inc['稳定'] = [dict(self.a['稳定'][0],日期=self.ds[3],可用=self.ds[5],至多股=1100)]
        self.inc['股本'] = [dict(self.a['股本'][0], 可用=self.ds[6],总股=9500,无限售股=7500,
                                有效至=self.ds[7])]
        r = self.run_case()['日线']
        self.assertEqual([r[i]['活跃下限股'] for i in [0,4,5,6,8]], [6000,6000,6900,6400,None])
        self.assertAlmostEqual(r[0]['活跃换手下限百分比'],100/7000*100)
        self.assertIsNone(r[-1]['换手百分比'])
        self.a['股本'][0]['总股']=10001
        with self.assertRaises(ValueError):
            self.run_case()

    def test_price_or_volume_unit(self):
        for bad in [dict(量额口径='后复权'), dict(成交股=100.1), dict(成交股=1),
                    dict(成交元=.1), dict(成交股=0), dict(收元=float('nan'))]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.a['日线'][0] = dict(example()['日线'][0], **bad)
                self.run_case()

    def test_ranks_buyback_nominee_and_names(self):
        for b in self.a['名单']:
            b['明细'][2:5] = [dict(person('内',110,'自然人'),名称='同名',名次=3),
                              dict(person('外',110,'自然人'),名称='同名',名次=3),
                              person('通道',300,'名义')]
        self.a['名单'][1]['明细'][6]=person('专户',122,'回购')
        last, now = self.run_case()['季度']
        self.assertEqual(last['流通']['剔除后人数'],9)
        self.assertIsNone(last['流通']['占比百分比'])
        self.assertIsNone(now['流通']['较上季百分点'])
        self.assertEqual(now['普通']['较上季百分点'],0)
        self.assertNotIn('名义',now['机构']['分组已见股'])
        self.a['名单'][-1]['明细'][3]['主体']='内'
        with self.assertRaises(ValueError):
            self.run_case()

    def test_fund_union_version_and_appearance(self):
        self.a['名单'][2]['明细'][0]=person('新',66,'ETF')
        q = self.run_case()['季度'][-1]
        self.assertEqual(q['机构']['机构已见股'], sum(range(100,110))+66)
        self.assertEqual(q['机构']['分组已见股']['ETF'],66)
        self.assertEqual(q['普通']['机构榜变动']['0'],dict(状态='本期未上榜',变化股=None))
        self.assertEqual(q['普通']['机构榜变动']['新']['状态'],'新上榜')
        self.assertEqual(len(q['机构']['主体']['1']['证据']),4)
        self.a['基金'][0]['股']+=1
        self.assertIsNone(self.run_case()['季度'][-1]['机构']['主体']['1']['可识别股'])

    def test_partial_history_and_real_zero(self):
        self.a['两融'][0]['融资买入元']=0
        self.a['两融'][-1]['融资买入元']=None
        info = self.run_case()['两融']
        self.assertEqual(info['缺报或不全'],self.ds[-2:])
        self.assertEqual(info['逐日'][0]['买入占成交百分比'],0)
        self.assertIsNone(info['逐日'][18]['等额天数'])
        r = info['逐日'][19]
        self.assertEqual(r['历史']['等额天数'],dict(样本=1,分位百分比=100))
        self.assertEqual([r['等额天数'],r['余额占流通百分比'],r['买入占成交百分比']],[.5,.625,10])

    def test_rolling_events(self):
        plan=self.a['事项'][0]
        latest = dict(plan,日期=self.ds[90],可用=self.ds[91],累计=2000)
        self.inc['事项']=[latest,latest,dict(plan,可用=self.ds[92]),dict(plan,批次='旧',状态='届满'),
                        dict(plan,批次='未知',累计=None),dict(plan,批次='窗外',起='2025-07-01',止='2025-07-01'),
                        dict(plan,批次='发行',类别='融资'),dict(plan,批次='转债',类别='转股')]
        r = {x['批次']:x for x in self.run_case()['事项']['逐批']}
        self.assertEqual(len(r),6)
        self.assertEqual(r['一期']['距上限'],1000)
        self.assertEqual(r['一期']['情景'][0]['消化天数'],25)
        self.assertTrue(all(not v['情景'] for k,v in r.items() if k!='一期'))
        self.assertEqual(self.run_case('2024-02-29')['事项']['截止次日起至'],'2025-02-28')

    def test_announcement_and_suspension(self):
        self.a['公告'].append(row(self.ds[61],时段='已核盘前',基本面=False,编号='B'))
        self.a['日线'][61] = row(self.ds[61],停牌=True)
        r = self.run_case()['反应']
        self.assertEqual([w['窗'] for w in r], [5,20,60])
        self.assertEqual(r[0]['首反应日'],self.ds[62])
        self.assertEqual(r[0]['重叠公告'],['B'])
        self.assertEqual(r[0]['窗内停牌'],[self.ds[61]])
        self.assertAlmostEqual(r[0]['后']['收益百分比'],10.)
        self.assertEqual(r[0]['后前倍数股'],1)
        self.a['公告'][0]['时段']='已核盘前'
        self.assertEqual(self.run_case()['反应'][0]['首反应日'],self.ds[60])

    def test_illiquid_or_truncated_windows(self):
        self.a['日线'][63]['复权批次']='新锚'
        r = self.run_case(self.ds[66])['反应']
        self.assertIsNone(r[0]['后']['收益百分比'])
        self.assertEqual(r[0]['后']['日均股'],100)
        self.assertIsNone(r[1]['后']['日均股'])
        self.a['日线'].pop(63)
        r = self.run_case()
        self.assertEqual(r['缺日线'],[self.ds[63]])
        self.assertIsNone(r['反应'][0]['后']['日均元'])


if __name__ == '__main__':
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open('x', encoding='utf8') as stream:
            json.dump(example(), stream, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(example(), ensure_ascii=False, indent=2))


class TestV11(unittest.TestCase):
    def setUp(self):
        self.a = example()
        self.ds = self.a['交易日']
        for b in self.a['名单']:
            b.update(可比组='甲', 尾数适用=True)

    def calc(self, **args):
        return analyze([self.a], '000000', '2024-06-30', **args)

    def test_treasury_conflict_and_equal_seats(self):
        old = self.a['名单'][1]
        old['明细'][0] = person('专户', 100, '回购')
        old.update(注称剔除回购=True, 榜外反例=[dict(主体='甲', 股=102)])
        for b in self.a['名单']:
            b['明细'][1] = person('代持', 101, '名义')
        p,q = self.calc()['季度']
        self.assertEqual(len(p['流通']['警示']), 2)
        self.assertIsNone(p['流通']['条件补位上限股'])
        self.assertEqual(q['流通']['同席比较']['席数'], 8)
        self.assertTrue(q['流通']['同席比较']['受限'])
        self.assertIsNone(q['流通']['较上季百分点'])

    def test_rank_bounds_and_temporary_separation(self):
        t = deepcopy(self.a['名单'][-1])
        t.update(日期='2024-04-30', 可用='2024-05-10')
        t['明细'][9] = person('乙', 150)
        self.a['临时榜'] = [t]
        r = self.calc()
        self.assertEqual(len(r['季度']), 2)
        v = {x['主体']:x for x in r['临时'][0]['条件变动']}
        self.assertEqual((v['9']['变化下界股'], v['9']['变化上界股']), (-109, -9))
        self.assertEqual(v['乙']['变化下界股'], 50)
        t['尾数适用'] = False
        self.assertNotIn('9', [x['主体'] for x in self.calc()['临时'][0]['条件变动']])

    def test_same_name_and_product_fill(self):
        self.a['基金'].append(row('2024-03-31', 主体='另码', 名称='1', 类别='主动基金', 股=101, 份额='D'))
        q = self.calc()['季度'][-1]
        self.assertTrue(all(q['机构']['主体'][i]['待核'] for i in ('1','另码')))
        self.assertNotIn('1', q['流通']['机构榜变动'])
        self.a['基金'][-1]['名称'] = '异名'
        for r in self.a['名单'][-2:]:
            r['明细'][1] = person('新', 120)
        for r in self.a['基金'][:2]:
            r['股'] = 60
        q = self.calc()['季度'][-1]
        self.assertEqual(q['机构']['主体']['1']['可识别股'], 60)
        item = next(x for x in q['条件变动'] if x['主体']=='1' and x['榜']=='普通')
        self.assertEqual((item['变化下界股'], item['变化上界股']), (-41,-41))

    def test_overlaps_and_adjusted_fields(self):
        self.a['稳定'].append(dict(self.a['稳定'][0], 主体='子', 互斥键='甲'))
        with self.assertRaises(ValueError):
            self.calc()
        self.a['稳定'].pop()
        self.a['日线'][0]['复权成交股'] = 100
        with self.assertRaises(ValueError):
            self.calc()

    def test_pair_rank_and_price_effect(self):
        self.a['两融'][-4].pop('融资余额元')
        self.a['日线'][-2]['收元'] = 11
        self.a['股本'].append(row(self.ds[-3], 总股=11000, 无限售股=9000, 限售股=2000, 有效至=self.ds[-1]))
        v = self.calc()['两融']['同窗'][0]
        z = v['分解']
        self.assertEqual(v['同样本数'], 4)
        self.assertLess(z['价格效应'], 0)
        self.assertLess(z['股本效应'], 0)
        self.assertAlmostEqual(z['净变化'], sum(z[k+'效应'] for k in ['余额','价格','股本']))
        self.a['股本'][1]['有效至'] = self.ds[-3]
        self.assertIsNone(self.calc()['两融']['同窗'][0]['同样本余额分位'])

    def test_event_benchmark_and_future(self):
        self.a['基准'] = [row(d, 名称='虚构指数', 收元=100 if i<=60 else 108, 批次='甲')
                         for i,d in enumerate(self.ds)]
        self.a['公告'].append(row(self.ds[59], 时段='盘后', 基本面=False, 编号='前'))
        a = self.calc()['反应'][0]
        self.assertAlmostEqual(a['后']['相对百分点'], 2)
        self.assertEqual(a['前']['交叠'], ['前'])
        self.assertFalse(a['后']['交叠'])
        self.a['基准'][62]['采集'] = '2024-08-01'
        self.assertIsNone(self.calc()['反应'][0]['后']['相对百分点'])
        self.a['基准'][62].update(采集=self.ds[62], 批次='乙')
        self.assertIsNone(self.calc()['反应'][0]['后']['相对百分点'])

    def test_partial_capital_and_visibility(self):
        self.a['股本'] = []
        self.a['总股快照'] = [row('2024-03-31', 总股=8000)]
        q = self.calc()['季度'][-1]
        self.assertIsNotNone(q['普通']['占比百分比'])
        self.assertIsNone(q['流通']['占比百分比'])
        self.a['户数'][1]['披露'] = '2024-04-01'
        with self.assertRaises(ValueError):
            self.calc()

    def test_excess_and_rates(self):
        self.assertEqual(self.calc(rates=[.15])['事项']['逐批'][0]['情景'][0]['消化天数'], 50)
        self.a['事项'][0].update(累计=3100, 状态='完成')
        with self.assertRaises(ValueError):
            self.calc()
        self.a['事项'][0]['超限依据'] = '虚构原件'
        r = self.calc()['事项']['逐批'][0]
        self.assertEqual(r['超计划'], 100)
        self.assertFalse(r['情景'])
        with self.assertRaises(ValueError):
            self.calc(rates=[0])
