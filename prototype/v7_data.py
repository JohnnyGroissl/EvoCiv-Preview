"""V7 development tasks: verified derivations, not broad intelligence benchmarks."""
import random
from collections import Counter
from grounded_audit import format_tolerant

FAMILIES=("math","ordering","strings","state","planning","rules")
SUFFIX=" Show concise reasoning if needed, then finish with a single line Final answer: VALUE."

def generate(seed, count, *, transfer=False, level=1, exclude=()):
    if count<6 or count%6 or not 1<=level<=3:
        raise ValueError("count must be a positive multiple of six; level 1-3")
    rng=random.Random(seed); seen=set(exclude); rows=[]
    for i in range(count):
        family=FAMILIES[i%6]
        for attempt in range(2000):
            a,b,c=[rng.randint(2,12*level+8) for _ in range(3)]
            names=[f"item-{j}" for j in rng.sample(range(1,10000),3)]
            x,y,z=names
            w="".join(rng.choices("abcdefghijklmnopqrstuvwxyz",k=5+level))
            v="".join(rng.choices("abcdefghijklmnopqrstuvwxyz",k=5+level))
            d=rng.randint(1,level+1)
            if family=="math":
                ans=a*b+c
                q=(f"A shipment has {a} boxes with {b} items each and {c} loose items. How many items altogether?" if transfer else f"Calculate {a} times {b}, then add {c}.")
                trace=f"{a} * {b} = {a*b}; {a*b} + {c} = {ans}."
            elif family=="ordering":
                ans=x
                q=(f"{z} finished after {y}; {y} finished after {x}. Who finished first?" if transfer else f"{x} is ahead of {y}, which is ahead of {z}. Which is first?")
                trace=f"The order from first to last is {x}, {y}, {z}."
            elif family=="strings":
                ans=w[:d]+v[-d:]
                q=(f"Create a code from the initial {d} characters of {w} followed by the trailing {d} characters of {v}." if transfer else f"Join the first {d} letters of {w} to the last {d} letters of {v}.")
                trace=f"The pieces are {w[:d]} and {v[-d:]}; joining them gives {ans}."
            elif family=="state":
                ans=a
                states=[]
                for _ in range(d):
                    ans=2*(ans+b);states.append(str(ans))
                q=(f"A counter starts at {a}. For {d} rounds, increase it by {b} and then multiply it by two. What is its final value?" if transfer else f"Start at {a}; repeat {d} times: add {b}, then double. Return the final value.")
                trace="Successive values: "+", ".join(states)+"."
            elif family=="planning":
                ans=(a+b-1)//b
                q=(f"Move {a} people using vehicles with {b} seats each. What is the minimum number of vehicles?" if transfer else f"Pack {a} objects into boxes of capacity {b}. What is the minimum number of boxes?")
                trace=f"{a}//{b} = {a//b} with remainder {a%b}; round up if remainder is nonzero."
            else:
                ans=x if (a+b)%2==0 else y
                q=(f"A switch chooses {x} for an even sum and {y} for an odd sum. Which does it choose for {a} plus {b}?" if transfer else f"Return {x} if {a}+{b} is even, otherwise return {y}.")
                trace=f"The sum is {a+b}, which is {'even' if (a+b)%2==0 else 'odd'}."
            prompt=q+SUFFIX
            if prompt not in seen:
                seen.add(prompt); rows.append({"id":i,"family":family,"prompt":prompt,"answer":str(ans),"reasoning":trace});break
        else:
            raise RuntimeError("Exhausted task family "+family)
    return rows

def training_messages(rows, reasoning):
    return [{"messages":[{"role":"user","content":r["prompt"]},{"role":"assistant","content":
        (r["reasoning"]+"\n" if reasoning else "")+"Final answer: "+r["answer"]}]} for r in rows]

def public_inputs(rows):
    return [{"id":r["id"],"family":r["family"],"prompt":r["prompt"]} for r in rows]

def grade(rows, outputs):
    if len(rows)!=len(outputs):raise ValueError("Incomplete inference")
    graded=[]
    for r,o in zip(rows,outputs):
        if r["id"]!=o["id"] or not isinstance(o["output"],str):raise ValueError("Invalid inference row")
        if set(o)-{"id","output","output_tokens_estimate","possibly_truncated","seconds","prompt_tokens"}:
            raise ValueError("Unexpected inference fields")
        graded.append({**r,**o,"correct":format_tolerant(o["output"],r["answer"])})
    return graded
