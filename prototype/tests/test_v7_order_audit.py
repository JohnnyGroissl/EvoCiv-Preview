import re
import sys
import unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_order_audit as audit
from v7_data import public_inputs

class OrderingAuditTests(unittest.TestCase):
    def test_counterbalanced_labels(self):
        rows=audit.suite(97031,60)
        self.assertEqual(rows,audit.suite(97031,60))
        self.assertEqual(len(rows),180)
        self.assertEqual(len({r["prompt"] for r in rows}),180)
        self.assertEqual(len({r["id"] for r in rows}),180)
        self.assertEqual(Counter((r["target"],r["position"]) for r in rows),
                         {(target,pos):30 for target in ("earliest","latest") for pos in range(3)})
        groups={}
        for r in rows:
            # Independently identify the source/sink of the relation graph.
            edges=[]
            for u,relation,v in re.findall(r"(item-\d+) finished (before|after) (item-\d+)",r["prompt"]):
                edges.append((u,v) if relation=="before" else (v,u))
            self.assertEqual(len(edges),2)
            sources={a for a,b in edges}-{b for a,b in edges}
            sinks={b for a,b in edges}-{a for a,b in edges}
            self.assertEqual(len(sources),1);self.assertEqual(len(sinks),1)
            self.assertIn(r["answer"],sources if r["target"]=="earliest" else sinks)
            mentions=list(dict.fromkeys(re.findall(r"item-\d+",r["prompt"])))
            self.assertEqual(mentions,r["mentions"])
            self.assertEqual(mentions[r["position"]],r["answer"])
            groups.setdefault(r["group"],set()).add(r["answer"])
        self.assertTrue(all(len(g)==1 for g in groups.values()))
        self.assertTrue(all(set(r)=={"id","family","prompt"} for r in public_inputs(rows)))

    def test_shortcut_detection(self):
        rows=audit.suite(2,12)
        shortcut=[{**r,"output":"Final answer: "+r["mentions"][0],"correct":r["position"]==0} for r in rows]
        perfect=[{**r,"output":"Final answer: "+r["answer"],"correct":True} for r in rows]
        result=audit.summarize(shortcut)
        self.assertAlmostEqual(result["all"]["accuracy"],1/3)
        self.assertEqual(result["all"]["selected_positions"],[36,0,0])
        self.assertEqual(result["all_three_correct"],0)
        self.assertEqual(audit.summarize(perfect)["all_three_correct"],12)
        self.assertEqual(audit.grouped_comparison(perfect,shortcut)["groups_improved"],12)

if __name__=="__main__":unittest.main()
