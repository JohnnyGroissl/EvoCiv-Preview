"""Trusted procedural environments and explicitly authorized external source ingestion."""
import hashlib
import json
import random
import re
import time
from pathlib import Path
import urllib.request
from urllib.parse import urlparse
from fast_data import cases

SOURCE="https://api.worldbank.org/v2/country?format=json&per_page=400"
TERMS="https://www.worldbank.org/ext/en/legal/terms-conditions/datasets"
FAMILIES=("calculation","ordering","strings","state","planning","rules")
METHODS=("frontier","repair","balanced")
BLENDS=("blend25","blend50","blend75")

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def task_pool(seed,n=36,level=3):
    if not 6<=n<=600: raise ValueError("Task count outside supported range")
    rng=random.Random(seed); out=[]; seen=set(); retries=0
    while len(out)<n:
        retries+=1
        if retries>n*100: raise RuntimeError("Could not generate unique task pool")
        i=len(out)
        f=FAMILIES[i%6]; d=(i//6)%max(1,min(level,6))+1
        a,b,c=[rng.randrange(2,10*d+2) for _ in range(3)]
        words=rng.sample(["amber","birch","coral","delta","elm","fern","gold","hazel"],3)
        x,y,z=words
        if f=="calculation":
            q=f"Compute ({a} + {b}) * {d} - {c}."
            ans=str((a+b)*d-c)
        elif f=="ordering":
            q=f"Object A weighs {a}, B weighs {b}, C weighs {c}. What is the middle weight after sorting?"
            ans=str(sorted([a,b,c])[1])
        elif f=="strings":
            q=f"Concatenate {x} and {y}. Return the first {d+2} letters of the result reversed."
            ans=(x+y)[:d+2][::-1]
        elif f=="state":
            q=f"Start at {a}. Repeat {d} times: add {b}, then double the result. Return the final value."
            v=a
            for _ in range(d): v=(v+b)*2
            ans=str(v)
        elif f=="planning":
            q=f"You need at least {a+b+c} units. Each package holds {d+2} units. What is the fewest whole packages needed?"
            ans=str((a+b+c+d+1)//(d+2))
        else:
            q=f"If {a} is divisible by {d+1}, output {x}; otherwise output {y} if {b}>{c}, else {z}."
            ans=x if a%(d+1)==0 else y if b>c else z
        r={"family":f,"difficulty":d,"prompt":q+" Give only the answer.","answer":ans}
        key=digest({"prompt":r["prompt"],"answer":r["answer"]})[:20]
        if key in seen: continue
        seen.add(key)
        out.append({**r,"id":key})
    return out

def valid_text(v,limit):
    return isinstance(v,str) and 0<len(v.strip())<=limit and not any(ord(c)<32 for c in v) and not any(c in v for c in "<>[]{}")

def source_rows(data):
    if not isinstance(data,list) or len(data)!=2 or not isinstance(data[0],dict) or not isinstance(data[1],list):
        raise ValueError("Unexpected World Bank response")
    if int(data[0].get("pages",0))!=1: raise ValueError("Incomplete country listing")
    facts=[]
    for row in data[1]:
        if not isinstance(row,dict): continue
        name,capital,code=row.get("name"),row.get("capitalCity"),row.get("id")
        region=row.get("region",{})
        if not isinstance(region,dict) or region.get("value")=="Aggregates" or region.get("id")=="NA": continue
        if not valid_text(name,90) or not valid_text(capital,90) or not isinstance(code,str) or not re.fullmatch("[A-Z]{3}",code): continue
        # Snapshot-specific facts, not a political claim or an unrestricted text scrape.
        facts.append({"id":code,"entity":name.strip(),"value":capital.strip(),"field":"capitalCity",
                      "prompt":f"According to World Bank country metadata, what capital city is listed for {name.strip()}? Give only the city name.",
                      "answer":capital.strip()})
    facts=sorted({r["id"]:r for r in facts}.values(),key=lambda r:r["id"])
    if len(facts)<50: raise ValueError("Insufficient source records")
    return facts

def fetch_source():
    req=urllib.request.Request(SOURCE,headers={"User-Agent":"EvoCiv research preview/0.1"})
    with urllib.request.urlopen(req,timeout=20) as res:
        final=urlparse(res.geturl())
        if final.scheme!="https" or final.hostname!="api.worldbank.org": raise ValueError("Unexpected source redirect")
        raw=res.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError("Source exceeds limit")
    data=json.loads(raw); facts=source_rows(data)
    return {"source":SOURCE,"terms":TERMS,"attribution":"World Bank: Country API metadata; extracted capitalCity fields",
            "retrieved_unix":time.time(),"raw_sha256":hashlib.sha256(raw).hexdigest(),"raw_json":data,"facts":facts,
            "facts_sha256":digest(facts),"scope":"Source extraction only; not cross-source truth verification."}

def validate_pack(pack):
    if pack.get("source")!=SOURCE or pack.get("terms")!=TERMS: raise ValueError("Unknown source")
    facts=source_rows(pack["raw_json"])
    if facts!=pack["facts"] or digest(facts)!=pack["facts_sha256"]: raise ValueError("Knowledge pack integrity mismatch")
    return facts

def fact_tasks(facts,seed,n=12):
    rng=random.Random(seed)
    rows=rng.sample(facts,min(n,len(facts)))
    return [{**r,"family":"source_recall","difficulty":1} for r in rows]

def fact_recall(rows):
    return [{"family":"source_recall","prompt":f"Which capital does the World Bank country listing give for {r['entity']}? Reply with just the city.",
             "answer":r["answer"],"id":r["id"]} for r in rows]

def select_method(history,round_index):
    # Learn a bounded curriculum policy from measured improvements, not model claims.
    import math
    groups={m:[] for m in METHODS+BLENDS}
    for r in history:
        if r.get("method") in groups and r.get("reward") is not None: groups[r["method"]].append(float(r["reward"]))
    for m in METHODS:
        if not groups[m]: return m
    total=sum(map(len,groups.values()))
    # Explore a new mixture periodically; exploit measured successful recipes otherwise.
    if total%3==0:
        for m in BLENDS:
            if not groups[m]: return m
    tried=[m for m in groups if groups[m]]
    return max(tried,key=lambda m:sum(groups[m])/len(groups[m])+0.20*math.sqrt(math.log(total+1)/len(groups[m])))

def select_knowledge(pool,probes,n=12):
    by_id={x["id"]:x for x in probes}
    if any(r["id"] not in by_id for r in pool): raise ValueError("Missing knowledge probes")
    for r in pool:
        x=by_id[r["id"]]
        if not isinstance(x.get("correct_count"),int) or not isinstance(x.get("samples"),int) or not 0<=x["correct_count"]<=x["samples"] or not x["samples"]: raise ValueError("Invalid source probe")
    return sorted(pool,key=lambda r:(by_id[r["id"]]["correct_count"]/by_id[r["id"]]["samples"],r["id"]))[:n]

def select_training(pool,attempts,method,seed,n=24):
    # Solvers own labels. Attempts are never trusted blindly.
    by_id={r["id"]:r for r in attempts}
    scored=[]
    for r in pool:
        result=by_id.get(r["id"])
        if not result or not isinstance(result.get("correct_count"),int) or not 0<=result["correct_count"]<=result.get("samples",0) or not result.get("samples"): raise ValueError("Missing or invalid probe")
        rate=result["correct_count"]/result["samples"]
        if method=="frontier": priority=1-abs(rate-.5)*2
        elif method=="repair": priority=1-rate
        elif method=="balanced": priority=0
        elif method in BLENDS:
            w=int(method[-2:])/100
            priority=w*(1-rate)+(1-w)*(1-abs(rate-.5)*2)
        else: raise ValueError("Unknown method")
        scored.append((priority,r))
    rng=random.Random(seed); rng.shuffle(scored)
    # Round-robin families avoids collapsing to a single task type.
    chosen=[]
    groups={f:sorted([x for x in scored if x[1]["family"]==f],key=lambda x:x[0],reverse=True) for f in FAMILIES}
    while len(chosen)<min(n,len(pool)):
        progress=False
        for f in FAMILIES:
            if groups[f] and len(chosen)<n:
                chosen.append(groups[f].pop(0)[1]); progress=True
        if not progress: break
    return chosen

def make_training(selected,seed,knowledge,replay):
    # Same number of records and same shared knowledge/replay for both arms.
    rng=random.Random(seed)
    rows=[{"prompt":r["prompt"],"answer":r["answer"]} for r in selected]
    rows += [{"prompt":r["prompt"],"answer":r["answer"]} for r in knowledge]
    rows += [{"prompt":r["prompt"],"answer":r["answer"]} for r in replay]
    rng.shuffle(rows)
    return rows

def eval_suite(seed,count=48,exclude=()):
    # Unique, balanced cases; confirmation excludes every screening prompt.
    from grounded_audit import make_suite
    from fast_data import FAMILIES as LEGACY
    rows=make_suite(seed,count,exclude)
    seen=set(exclude)|{r["prompt"] for r in rows}
    groups={f:[] for f in LEGACY}
    rng=random.Random(seed+91)
    for _ in range(500):
        for r in cases(rng.randrange(2**31),6,evaluation=True):
            g=groups[r["family"]]
            if len(g)<2 and r["prompt"] not in seen:
                g.append(r);seen.add(r["prompt"])
        if all(len(g)==2 for g in groups.values()):
            return rows+[r for f in LEGACY for r in groups[f]]
    raise RuntimeError("Could not construct a disjoint legacy evaluation suite")

def validate_eval(rows,expected):
    if not rows or len(rows)!=len(expected): raise ValueError("Incomplete evaluation")
    keys=lambda r:(r["family"],r["prompt"],r["answer"])
    if len({r["prompt"] for r in expected})!=len(expected): raise ValueError("Duplicate evaluation prompt")
    if [keys(r) for r in rows]!=[keys(r) for r in expected]: raise ValueError("Evaluation differs from assigned cases")
    if any(type(r.get("correct")) is not bool or type(r.get("strict")) is not bool for r in rows):
        raise ValueError("Invalid evaluation score labels")
