import sys
import unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_repair as repair
from v7_data import generate,FAMILIES
from v7_lab import prompts

class RepairTests(unittest.TestCase):
    def test_paired_lessons(self):
        a,b=repair.lessons(8,120)
        self.assertEqual([(r["family"],r["answer"]) for r in a],[(r["family"],r["answer"]) for r in b])
        self.assertFalse(prompts(a)&prompts(b))
        self.assertEqual((a,b),repair.lessons(8,120))
        self.assertEqual(Counter(r["family"] for r in a),{f:20 for f in FAMILIES})
        for row in b:
            if row["family"]=="state":
                self.assertIn("Round 1:",row["reasoning"])
                self.assertIn("* 2",row["reasoning"])
            if row["family"]=="ordering":
                self.assertFalse(row["prompt"].startswith(row["answer"]))
    def test_plan(self):
        history=generate(1729,240)
        excluded=prompts(history)
        plan=repair.build_plan(65011,120,history,excluded)
        seen=set(excluded)
        for name in ("screen","confirm","final"):
            rows=plan[name]
            self.assertEqual(len(rows),120)
            self.assertEqual(len({r["id"] for r in rows}),120)
            self.assertFalse(seen&prompts(rows));seen.update(prompts(rows))
            self.assertEqual(sum(r["school_level"]==1 for r in rows),60)
        a,b=[plan["data"][k] for k in ("legacy","explicit")]
        for data in (a,b):
            self.assertEqual(len(data["train"]),240)
            self.assertEqual(len(prompts(data["train"])),240)
            self.assertEqual(len(prompts(data["train"])&excluded),120)
            self.assertEqual(Counter(r["family"] for r in data["train"]),{f:40 for f in FAMILIES})
            self.assertFalse(prompts(data["valid"])&seen)
            self.assertFalse((prompts(data["train"])-excluded)&seen)
            self.assertFalse(prompts(data["train"])&prompts(data["valid"]))
        self.assertEqual(prompts(a["train"])&prompts(b["train"]),prompts(a["train"])&excluded)
        self.assertFalse(prompts(a["valid"])&prompts(b["valid"]))

if __name__=="__main__":unittest.main()
