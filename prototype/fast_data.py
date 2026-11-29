"""Deterministic, mechanically scored development tasks; not a general intelligence benchmark."""
import json
import random
from pathlib import Path

FAMILIES = ("arithmetic", "logic", "strings", "code_trace", "reading", "instructions")
RECIPES = {"mixed": FAMILIES, "reasoning": ("arithmetic","logic","code_trace"),
           "language": ("strings","reading","instructions"),
           "transfer": ("logic","strings","code_trace","reading")}

def cases(seed, count, recipe="mixed", evaluation=False):
    rng = random.Random(seed)
    families = RECIPES[recipe]
    out = []
    for i in range(count):
        f = families[i % len(families)]
        a,b,c = [rng.randrange(2, 70 if not evaluation else 160) for _ in range(3)]
        vocab = ["amber","birch","coral","delta","elm","fern","gold","hazel"]
        if evaluation:
            words = [f"token{j:05d}" for j in rng.sample(range(10000), 3)]
        else:
            words = rng.sample(vocab, 3)
        x,y,z = words
        if f == "arithmetic":
            q = f"Calculate {a} + {b} - {c}." if not evaluation else f"Start with {a}. Subtract {c}, then add {b}. What is the result?"
            ans = str(a+b-c)
        elif f == "logic":
            q = f"A is {a}, B is {b}. Is A strictly greater than B? Reply yes or no." if not evaluation else f"Two boxes hold {a} and {b} items. Does the first contain more? Reply yes or no."
            ans = "yes" if a>b else "no"
        elif f == "strings":
            q = f"Reverse the letters of {x}." if not evaluation else f"Spell {x} backwards, with no spaces."
            ans = x[::-1]
        elif f == "code_trace":
            q = f"What integer does Python evaluate: ({a} + {b}) % {c}?" if not evaluation else f"In Python, x = {a}; x += {b}; print(x % {c}). What is printed?"
            ans = str((a+b)%c)
        elif f == "reading":
            q = f"Rae owns a {x} notebook. Kim owns a {y} notebook. What color is Kim's notebook?" if not evaluation else f"The {y} notebook belongs to Kim; Rae has the {x} one. Which color belongs to Kim?"
            ans = y
        else:
            q = f"Of {x}, {y}, {z}, return the second word only." if not evaluation else f"Ignore the first and third entries: {x} | {y} | {z}. Return the remaining entry."
            ans = y
        out.append({"family":f,"prompt":q+" Give only the answer.","answer":ans})
    return out

def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(row)+"\n" for row in rows))

def training(folder, seed, recipe, count=120):
    folder.mkdir(parents=True, exist_ok=False)
    for name,rows in (("train",cases(seed,count,recipe)),("valid",cases(seed+1,24,"mixed"))):
        write_jsonl(folder/(name+".jsonl"), ({"messages":[{"role":"user","content":r["prompt"]},{"role":"assistant","content":r["answer"]}]} for r in rows))

def normalize(s):
    return s.strip().lower().rstrip(".!").strip()

def score(rows):
    groups = {}
    for r in rows:
        groups.setdefault(r["family"],[]).append(bool(r["correct"]))
    return {"all":sum(bool(r["correct"]) for r in rows)/len(rows),
            **{k:sum(v)/len(v) for k,v in groups.items()}}
