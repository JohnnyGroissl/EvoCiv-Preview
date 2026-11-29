import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import evolution_policy as e

class EvolutionPolicyTests(unittest.TestCase):
    def test_founder_and_bounded_mutation(self):
        parent=dict(e.DEFAULT)
        self.assertEqual(e.propose(parent,[],10)[0],parent)
        history=[{"genome":parent,"reward":0}]
        child,mutation=e.propose(parent,history,10)
        self.assertEqual(len(mutation["changed"]),1)
        self.assertEqual(parent,e.DEFAULT)
        self.assertEqual(e.propose(parent,history,10),(child,mutation))
        self.assertNotEqual(e.key(child),e.key(parent))
    def test_genome_validation(self):
        for bad in ({**e.DEFAULT,"level":9},{**e.DEFAULT,"replay":True},{**e.DEFAULT,"command":"foo"}):
            with self.assertRaises(ValueError):e.validate(bad)
    def test_frontier_and_failure(self):
        rows=[{"family":"math","id":str(i),"difficulty":i} for i in range(3)]
        probes={"0":(0,2),"1":(1,2),"2":(2,2)}
        self.assertEqual(e.curriculum(rows,probes,["math"],e.DEFAULT,1,1)[0]["id"],"0")
        self.assertEqual(e.curriculum(rows,probes,["math"],{**e.DEFAULT,"strategy":"frontier"},1,1)[0]["id"],"1")
    def test_no_reward_for_unconfirmed_gain(self):
        good={"passed":True,"paired":{"delta":.25}}
        bad={"passed":False,"paired":{"delta":.1}}
        self.assertEqual(e.fitness(good,bad),0)
        self.assertEqual(e.fitness(good,good),.25)
        self.assertEqual(e.fitness(bad,None),0)
if __name__=="__main__":unittest.main()
