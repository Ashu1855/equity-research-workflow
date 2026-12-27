from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/demo'
sys.path.insert(0, str(ROOT / '脚本'))
import case_review as cases
import model
import v7


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.data, self.frozen, self.case = [model.load(DEMO / (name + '.json'))
                                             for name in ('evidence', 'sealed', 'case')]

    def test_scope(self):
        for mode in ('full', 'industry', 'chips', 'growth'):
            self.assertEqual(v7.plan('练习厂', [], mode)['modules'], cases.ROUTES[mode])
        self.assertNotIn(v7.skill(6), v7.plan('练习厂', [], 'research')['steps'])
        self.assertEqual(cases.seal(self.data, model.load(DEMO/'opinion.json')), self.frozen)
        out = cases.review(self.data, self.frozen, self.case)
        self.assertNotIn('估值', out['modules'])
        self.case['scope'] = 'all'
        with self.assertRaises(ValueError):
            cases.review(self.data, self.frozen, self.case)

    def test_industry(self):
        inputs = [model.load(DEMO / (name + '.json')) for name in
                  ('industry-evidence', 'industry-sealed', 'industry')]
        self.assertEqual(cases.review(*inputs)['modules'], list(cases.INDUSTRY))
        inputs[-1]['modules']['估值'] = {}
        with self.assertRaises(ValueError):
            cases.review(*inputs)

    def test_changed_evidence_and_future(self):
        self.data['sources'][0]['claim'] += '更正'
        with self.assertRaisesRegex(ValueError, '重新独审'):
            cases.review(self.data, self.frozen, self.case)
        self.data['sources'][0]['available'] = '2027-01-01'
        with self.assertRaisesRegex(ValueError, '截止日'):
            cases.packet(self.data)

    def test_false_clearance(self):
        for change in (lambda x: x.update(author=self.frozen['opinion']['reviewer']),
                       lambda x: x['conclusion'].update(refs=['missing']),
                       lambda x: x['tracking'][0].update(review='2025-01-01'),
                       lambda x: x['resolution'].update(status='未解决'),
                       lambda x: x['modules'].pop('公司反查')):
            item = deepcopy(self.case)
            change(item)
            with self.assertRaises(ValueError):
                cases.review(self.data, self.frozen, item)

    def test_no_duplicate_or_nonfinite(self):
        for text in ('{"x":1,"x":2}', '{"y":1e999}'):
            with self.assertRaises(ValueError):
                model.parse(text)


def node_ready():
    if not shutil.which('node'):
        return False
    version = subprocess.check_output(['node', '-v'], text=True)
    return int(version.split('.')[0][1:]) >= 20


@unittest.skipUnless(node_ready(), 'Optional models require Node.js 20+')
class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = model.load(model.V2 / '增长输入.json')
        cls.trial = model.growth(cls.base)
        cls.review = model.load(DEMO / 'valuation.json')

    def test_node_suite(self):
        subprocess.run(['node', '--test', str(model.V2 / '增长测试.mjs')], check=True)

    def test_bridge_and_discount(self):
        out = model.price(self.trial, self.review)['result']
        self.assertAlmostEqual(out['exitPE'][0]['perShare'], 13.86700469324)
        self.assertLess(out['stress'][0]['stableDCF']['equity'], out['stableDCF']['equity'])
        self.assertEqual(out['marketCap'], 140)
        self.assertNotEqual(self.trial['scenarios']['plan'], self.trial['scenarios']['delay'])

    def test_unreviewed_or_inconsistent(self):
        for change in (lambda x: x.update(approved=False),
                       lambda x: x.update(reviewer=x['author']),
                       lambda x: x['bridge']['rows'][0].update(available=0),
                       lambda x: x['bridge'].update(supply='freeze'),
                       lambda x: x['valuation']['shareCapital'].update(count=10),
                       lambda x: x['valuation']['method'].update(perpetualGrowthPct=10)):
            item = deepcopy(self.review)
            change(item)
            with self.assertRaises(ValueError):
                model.price(self.trial, item)
        changed = deepcopy(self.trial)
        changed['input']['version'] = '20251231-v2'
        with self.assertRaises(ValueError):
            model.price(changed, self.review)

    def test_demand_matrix(self):
        low, high = deepcopy(self.base), deepcopy(self.base)
        low['demand'], high['demand'] = '压力', '上行'
        with self.assertRaises(ValueError):
            model.matrix([low, self.base, high])
        low['segments'][0]['industry'][0] = 2
        high['segments'][0]['industry'][0] = 9
        grid = model.matrix([low, self.base, high])
        self.assertEqual(sum(len(t['scenarios']) for t in grid.values()), 9)
        high['code'] = 'BAD'
        with self.assertRaises(ValueError):
            model.matrix([low, high, self.base])
