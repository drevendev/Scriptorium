"""Synthetic controls for exact, opt-in catalogue sensitivity."""
import unittest
from fractions import Fraction
from scriptorium.neighbor_pool_sensitivity import add_pool_sensitivity
from scriptorium.measured_neighbors import _decimal


def report(values):
    keys=list(values); anchor=keys[0]
    spans=[max(v[i] for v in values.values())-min(v[i] for v in values.values()) for i in range(3)]
    def d(k):
        return sum((Fraction(abs(a-b),s) if s else 0 for a,b,s in zip(values[anchor],values[k],spans)),Fraction(0))/3
    peers=sorted(keys[1:],key=d) if any(spans) else []
    return {'schema':'test','status':'RANKED' if peers else 'NO_VARIATION','anchor':{'key':anchor},'pool_keys':keys,
            'metrics':[{'id':str(i),'anchor_value':str(x)} for i,x in enumerate(values[anchor])],
            'neighbors':[{'edition':{'key':k},'values':list(map(str,values[k])),'distance':_decimal(d(k))} for k in peers]}

class PoolSensitivityTest(unittest.TestCase):
    def audit(self, values):
        return add_pool_sensitivity(report(values),_decimal)['pool_sensitivity']
    def test_flip(self):
        a=self.audit({'a':(0,0,0),'b':(1,0,0),'c':(0,1,0),'d':(100,2,0)})
        f=next(f for f in a['folds'] if f['omitted_key']=='d')
        self.assertEqual(f['fixed_first_key'],'b')
        self.assertEqual(f['recomputed_first_key'],'b') # exact tie, catalogue order
        a=self.audit({'a':(0,0,0),'c':(0,1,0),'b':(1,0,0),'d':(100,2,0)})
        f=next(f for f in a['folds'] if f['omitted_key']=='d')
        self.assertEqual((f['fixed_first_key'],f['recomputed_first_key']),('b','c'))
        self.assertTrue(f['first_changed_vs_fixed'])
        self.assertEqual(a['winner_preserving_changes'],1)
    def test_winner_removed_separate(self):
        a=self.audit({'a':(0,0,0),'b':(1,0,0),'c':(2,0,0)})
        self.assertEqual(a['winner_preserving_ranked_folds'],1)
        self.assertTrue(a['folds'][0]['baseline_winner_removed'])
        self.assertEqual(a['folds'][0]['fixed_first_key'],'c')
    def test_no_peers_after_removal(self):
        a=self.audit({'a':(0,0,0),'b':(1,0,0)})
        self.assertEqual(a['status'],'PARTIAL')
        self.assertEqual(a['folds'][0]['status'],'NO_COMPATIBLE_PEERS')
        self.assertIsNone(a['folds'][0]['first_changed_vs_fixed'])
    def test_constant_after_removal(self):
        a=self.audit({'a':(0,0,0),'b':(0,0,0),'c':(1,0,0)})
        self.assertEqual(a['winner_preserving_unranked_folds'],1)
        self.assertEqual(a['folds'][1]['status'],'NO_VARIATION')
        self.assertIsNone(a['folds'][1]['max_rank_shift'])
    def test_no_variation(self):
        a=self.audit({'a':(0,0,0),'b':(0,0,0)})
        self.assertEqual(a['status'],'NOT_RUN')
        self.assertEqual(a['folds'],[])
    def test_partial_ranking_rejected(self):
        r=report({'a':(0,0,0),'b':(1,0,0),'c':(2,0,0)})
        r['neighbors'].pop()
        with self.assertRaises(ValueError): add_pool_sensitivity(r,_decimal)

if __name__=='__main__': unittest.main()
