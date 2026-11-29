"""Counterbalanced ordering diagnostic; inference only, no model selection."""
import argparse
import itertools
import json
import platform
import random
import sys
import time
import uuid
from pathlib import Path
import fast_research as lab
import v7_lab as v7
from grounded_audit import format_tolerant
from v7_public import ROOT, frozen_models
from v7_repair import PROTOCOL as REPAIR_PROTOCOL

PROTOCOL="v7-order-counterbalance-v1"

def suite(seed,groups):
    if groups<6 or groups%2:raise ValueError("Even group count required")
    rng=random.Random(seed);rows=[]
    # IDs never used by the original generator. Each underlying order is
    # evaluated in three equivalent presentations with different answer positions.
    names=rng.sample(range(10001,100000),3*groups)
    for group in range(groups):
        x,y,z=[f"item-{n}" for n in names[3*group:3*group+3]]
        earliest=group%2==0
        answer=x if earliest else z
        edges=[(x,y),(y,z)]
        choices={i:[] for i in range(3)}
        for order in itertools.permutations(edges):
            for reversals in itertools.product((False,True),repeat=2):
                clauses=[];mentions=[]
                for (a,b),reverse in zip(order,reversals):
                    u,v=(b,a) if reverse else (a,b)
                    rel="after" if reverse else "before"
                    clauses.append(f"{u} finished {rel} {v}")
                    mentions.extend((u,v))
                unique=list(dict.fromkeys(mentions))
                choices[unique.index(answer)].append(("; ".join(clauses),unique))
        for position in range(3):
            clause,mentions=rng.choice(choices[position])
            prompt=clause+(". Which item finished earliest?" if earliest else ". Which item finished latest?")
            prompt+=" Show concise reasoning if needed, then finish with a single line Final answer: VALUE."
            rows.append({"id":len(rows),"family":"ordering","group":group,
                         "target":"earliest" if earliest else "latest","position":position,
                         "mentions":mentions,"answer":answer,"prompt":prompt})
    rng.shuffle(rows)
    return rows

def summarize(rows):
    groups={}
    for row in rows:
        groups.setdefault(row["group"],[]).append(row)
    if any(len(g)!=3 or {r["position"] for r in g}!={0,1,2} for g in groups.values()):
        raise ValueError("Incomplete matched groups")
    def stats(items):
        correct=sum(r["correct"] for r in items)
        selected=[]
        for r in items:
            hits=[i for i,name in enumerate(r["mentions"]) if format_tolerant(r["output"],name)]
            selected.append(hits[0] if len(hits)==1 else None)
        return {"n":len(items),"correct":correct,"accuracy":correct/len(items),
                "selected_positions":[selected.count(i) for i in range(3)],
                "unparsed":selected.count(None)}
    return {"all":stats(rows),
            "by_answer_position":{str(i):stats([r for r in rows if r["position"]==i]) for i in range(3)},
            "by_target":{t:stats([r for r in rows if r["target"]==t]) for t in ("earliest","latest")},
            "all_three_correct":sum(all(r["correct"] for r in g) for g in groups.values()),
            "none_correct":sum(not any(r["correct"] for r in g) for g in groups.values()),
            "groups":len(groups)}

def grouped_comparison(candidate,parent):
    def counts(rows):
        result={}
        for r in rows:result[r["group"]]=result.get(r["group"],0)+int(r["correct"])
        return result
    if [(r["id"],r["prompt"],r["answer"]) for r in candidate]!=[(r["id"],r["prompt"],r["answer"]) for r in parent]:
        raise ValueError("Mismatched audit rows")
    c,p=counts(candidate),counts(parent)
    return {"groups_improved":sum(c[k]>p[k] for k in p),
            "groups_regressed":sum(c[k]<p[k] for k in p),
            "groups_tied":sum(c[k]==p[k] for k in p),
            "accuracy_delta":(sum(c.values())-sum(p.values()))/(3*len(p))}

def checkpoints(folder,founder,founder_hash,receipt):
    report=lab.read(folder/"report.json")
    if not report or not report.get("complete") or report.get("protocol")!=REPAIR_PROTOCOL:
        raise ValueError("Completed repair experiment required")
    if report["founder"]!=founder or report["founder_report_sha256"]!=founder_hash or report["receipt"]!=receipt:
        raise ValueError("Repair lineage mismatch")
    if lab.sha(folder/"plan.json")!=report["plan_sha256"]:raise ValueError("Repair plan hash mismatch")
    results={"base":None,"founder":founder}
    for name in ("legacy-2e-06","explicit-2e-06","explicit-1e-05"):
        rec=report["candidates"][name]["checkpoint"]
        if Path(rec["adapter"]).resolve()!=(folder/name/"adapter").resolve():
            raise ValueError("Repair checkpoint path mismatch")
        lab.verify_version(rec);results[name]=rec
    return results

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 12<=args.groups<=120 or args.groups%2 or not 5<=args.minutes<=180 or not 64<=args.max_tokens<=384:
        raise ValueError("Invalid audit budget")
    for value,prefix in ((args.founder,"learn-"),(args.repair,"repair-")):
        if not value.startswith(prefix) or not value[len(prefix):].isalnum():raise ValueError("Invalid source ID")
    lab.ROOT=ROOT
    with lab.exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        source=ROOT/"runs"/args.founder
        original,models=frozen_models(source,"smol3B")
        old=ROOT/"repair_trials"/args.repair
        source_hash=lab.sha(source/"report.json")
        repair_hash=lab.sha(old/"report.json")
        records=checkpoints(old,models["reasoning"],source_hash,original["receipt"])
        model,receipt=v7.prepare_model("smol3B",deadline)
        if receipt!=original["receipt"]:raise ValueError("Base model receipt mismatch")
        folder=ROOT/"order_audits"/("order-"+uuid.uuid4().hex[:10]);folder.mkdir(parents=True)
        report={"protocol":PROTOCOL,"complete":False,"seed":args.seed,"groups":args.groups,
                "max_tokens":args.max_tokens,"founder":args.founder,"repair":args.repair,
                "founder_report_sha256":source_hash,"repair_report_sha256":repair_hash,"receipt":receipt,
                "warning":"Diagnostic only. Three correlated prompts per underlying order; grouped comparisons are descriptive, not independent significance tests. New five-digit identifiers also change input distribution.",
                "models":{}}
        def save():lab.atomic(folder/"report.json",report)
        save();print("Ordering audit:",folder,flush=True)
        try:
            rows=suite(args.seed,args.groups)
            lab.atomic(folder/"suite.json",rows);report["suite_sha256"]=lab.sha(folder/"suite.json");save()
            results={}
            for name,rec in records.items():
                result=v7.evaluate(model,lab.verify_version(rec),rows,folder,name,args,deadline)
                results[name]=result["rows"]
                report["models"][name]={"checkpoint":rec,"ordering":summarize(result["rows"]),
                    "possibly_truncated":result["possibly_truncated"],"raw_sha256":lab.sha(folder/(name+".raw.json"))};save()
            report["vs_founder"]={name:grouped_comparison(items,results["founder"]) for name,items in results.items() if name!="founder"}
            if lab.sha(source/"report.json")!=source_hash or lab.sha(old/"report.json")!=repair_hash:
                raise ValueError("Source report changed")
            for rec in records.values():lab.verify_version(rec)
            report["complete"]=True;save()
        except BaseException as e:
            report["error"]=str(e);save();raise
        finally:print("Ordering audit report:",folder/"report.json",flush=True)
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--founder",required=True);p.add_argument("--repair",required=True)
    p.add_argument("--groups",type=int,default=60);p.add_argument("--seed",type=int,default=97031)
    p.add_argument("--max-tokens",type=int,default=192);p.add_argument("--minutes",type=int,default=45)
    run(p.parse_args())

if __name__=="__main__":main()
