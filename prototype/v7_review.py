"""Read-only summaries of V7 qualification/learning evidence; no MLX dependency."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import fast_research as lab
from fast_data import score
from v7_data import grade

ROOT=lab.ROOT.parent/"v7_foundation"

def verify_result(folder,label,suite,reported):
    raw=lab.read(folder/(label+".raw.json"))
    if not raw:raise ValueError("Missing raw evidence: "+label)
    rows=grade(suite,raw)
    actual=score(rows)
    if actual!=reported["scores"] or len(rows)!=reported["n"]:
        raise ValueError("Reported score does not match raw evidence: "+label)
    mistakes=Counter()
    examples={}
    for r in rows:
        if r["correct"]:continue
        why="possibly_truncated" if r.get("possibly_truncated") else "incorrect_or_unparsed"
        mistakes[why]+=1
        examples.setdefault(r["family"],{"question":r["prompt"],"expected":r["answer"],"output":r["output"]})
    return {"n":len(rows),"scores":actual,"mistakes":dict(mistakes),"examples":examples,
            "inference_seconds":sum(r.get("seconds",0) for r in rows)},{"rows":rows,"scores":actual}

def review(folder):
    report=lab.read(folder/"report.json")
    if not report:raise ValueError("Missing run report")
    result={"run":folder.name,"protocol":report["protocol"],"command":report["command"],"complete":report["complete"],
            "error":report.get("error"),"seed":report["seed"],"models":{}}
    if report["command"]=="qualify":
        if not report["models"]:return result
        path=folder/"suite.json"
        if report.get("suite_sha256") and lab.sha(path)!=report["suite_sha256"]:
            raise ValueError("Qualification suite digest mismatch")
        suite=lab.read(path)
        for name,record in report["models"].items():
            result["models"][name],_=verify_result(folder,name,suite,record)
    elif report["command"]=="learn":
        if not report.get("holdout"):return result
        path=folder/"holdout.json"
        if lab.sha(path)!=report["datasets"]["holdout"]:raise ValueError("Holdout digest mismatch")
        suite=lab.read(path);rows={}
        for name,record in report["holdout"].items():
            result["models"][name],rows[name]=verify_result(folder,name+"-holdout",suite,record)
        paired={k:lab.paired(rows[a],rows[b]) for k,a,b in
                (("reasoning_vs_base","reasoning","base"),("answer_vs_base","answer","base"),("reasoning_vs_answer","reasoning","answer"))}
        if paired!=report["paired"]:raise ValueError("Reported paired results do not match raw evidence")
        result["paired"]=paired
    else:raise ValueError("Unknown research command")
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--run",help="Run directory name; default latest")
    a=p.parse_args()
    if a.run:
        if not any(a.run.startswith(x) and a.run[len(x):].isalnum() for x in ("learn-","qualify-")):
            raise ValueError("Invalid run ID")
        folder=ROOT/"runs"/a.run
    else:
        reports=list((ROOT/"runs").glob("*/report.json"))
        if not reports:raise ValueError("No V7 run reports")
        folder=max(reports,key=lambda p:p.stat().st_mtime).parent
    print(json.dumps(review(folder),indent=2))
if __name__=="__main__":main()
