import unittest

from _common import *  # noqa: F401,F403
from otherwise.intent import plan_intent

AXES = ['tone\tdark|light', 'detail\tplain|rich']
OPTIONS = ['base\ttone=light|detail=plain', 'a\ttone=dark|detail=plain', 'b\ttone=dark|detail=rich',
           'c\ttone=light|detail=rich', 'a2\ttone=dark|detail=plain', 'base2\ttone=light|detail=plain', 'partial\ttone=dark']
COMPARISONS = ['dark\tbase\ta\tyes', 'detail\tbase\tc\tyes', 'mixed\tbase\tb\tyes',
               'dark2\ta2\tbase2\tyes', 'partial\tbase\tpartial\tyes', 'unverified\tbase2\ta\tno']
START = ['1\tBASELINE\tbase\t', '2\tDISSATISFIED\tbase\t']


def plan(*events):
    return plan_intent(AXES, OPTIONS, COMPARISONS, START + list(events))


class IntentTest(unittest.TestCase):
    def test_dissatisfaction_is_not_direction(self):
        self.assertEqual(['STATE\tbase\topen\tEXPLORE\t', 'AXIS\tdetail\tUNKNOWN\t\t0', 'AXIS\ttone\tUNKNOWN\t\t0',
                          'NEXT\tdark\ttone\t188722\t0', 'NEXT\tdark2\ttone\t188722\t0', 'NEXT\tdetail\tdetail\t188722\t0'], plan())
        self.assertEqual('STATE\tbase\tclosed\tHOLD\t', plan_intent(AXES, OPTIONS, COMPARISONS, START[:1])[0])

    def test_single_axis_votes_and_information_gain(self):
        out = plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB')
        self.assertIn('EVIDENCE\ttone\tdark\tlight\tdetail=plain\t1\t0', out)
        self.assertEqual(['NEXT\tdetail\tdetail\t188722\t0', 'NEXT\tdark2\ttone\t143156\t1'], [x for x in out if x.startswith('NEXT\t')])
        self.assertEqual('STATE\tbase\topen\tEXPLORE\t', out[0])
        repeated = plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB', '5\tSHOW\tdark2\t', '6\tVOTE\tdark2\tA')
        self.assertIn('EVIDENCE\ttone\tdark\tlight\tdetail=plain\t2\t0', repeated)
        conflict = plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB', '5\tSHOW\tdark2\t', '6\tVOTE\tdark2\tB')
        self.assertIn('EVIDENCE\ttone\tdark\tlight\tdetail=plain\t1\t1', conflict)

    def test_outcomes_are_not_attribution(self):
        out = plan('3\tSHOW\tmixed\t', '4\tVOTE\tmixed\tB', '5\tSHOW\tpartial\t', '6\tVOTE\tpartial\tB',
                   '7\tSHOW\tunverified\t', '8\tVOTE\tunverified\tB', '9\tSHOW\tdark\t')
        self.assertFalse(any(x.startswith('EVIDENCE\t') for x in out))
        for cid in ('mixed', 'partial', 'unverified'):
            self.assertIn(f'OUTCOME\t{cid}\tB\tUNATTRIBUTED', out)
        self.assertIn('OUTCOME\tdark\tPENDING\tCURRENT', out)
        for vote in ('TIE', 'NEITHER', 'UNSURE', 'WITHDRAW'):
            self.assertFalse(any(x.startswith('EVIDENCE\t') for x in plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB', f'5\tVOTE\tdark\t{vote}')))

    def test_explicit_intent_and_reopening(self):
        directed = plan('3\tREQUIRE\ttone\tdark')
        self.assertEqual('STATE\tbase\topen\tREFINE\ttone', directed[0])
        self.assertFalse(any(x.startswith('NEXT\t') for x in directed))
        self.assertEqual('STATE\ta\tclosed\tHOLD\t', plan('3\tREQUIRE\ttone\tdark', '4\tACCEPT\ta\t')[0])
        with self.assertRaises(ValueError):
            plan('3\tREQUIRE\ttone\tdark', '4\tACCEPT\tbase\t')
        reopened = plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB', '5\tREOPEN\ttone\t', '6\tVOTE\tdark\tA')
        self.assertIn('OUTCOME\tdark\tA\tHISTORICAL', reopened)
        self.assertIn('AXIS\ttone\tUNKNOWN\t\t1', reopened)
        self.assertFalse(any(x.startswith('EVIDENCE\t') for x in reopened))
        self.assertEqual('STATE\tbase\topen\tDELEGATE\t', plan('3\tDELEGATE\ttone\t', '4\tDELEGATE\tdetail\t')[0])

    def test_invalid_or_context_changed_feedback_does_not_leak(self):
        for events in [('3\tVOTE\tdark\tA',), ('2\tVOTE\tdark\tA',), ('3\tDISSATISFIED\ta\t',)]:
            with self.assertRaises(ValueError):
                plan(*events)
        with self.assertRaises(ValueError):
            plan_intent(AXES, OPTIONS, COMPARISONS + ['duplicate\ta\tbase\tyes'], START)
        changed = plan('3\tSHOW\tdark\t', '4\tVOTE\tdark\tB', '5\tACCEPT\tc\t', '6\tEXPLORE\tc\t')
        self.assertFalse(any(x.startswith('NEXT\tdark2\t') for x in changed))
        self.assertEqual('STATE\tc\topen\tEXPLORE\t', changed[0])
