"""Read-only regrading of immutable V7 public audit evidence; no inference."""
import argparse
import json
from pathlib import Path
import fast_research as lab
import public_benchmark as pb
from v7_public import ROOT

PROTOCOL="v7-public-arc-explicit-choice-v2"

def regrade(folder):
    original=lab.read(folder/"report.json")
    if not original or not original.get("complete"):raise ValueError("Complete original audit required")
    if original.get("protocol")!="v7-independent-public-v1":raise ValueError("Unsupported original protocol")
    path=folder/"suite.json"
    if lab.sha(path)!=original["suite_sha256"]:raise ValueError("Suite hash mismatch")
    suite=lab.read(path)
    models=original["models"]
    if "base" not in models:raise ValueError("Missing baseline")
    report={"protocol":PROTOCOL,"original_report_sha256":lab.sha(folder/"report.json"),
            "suite_sha256":original["suite_sha256"],"grader_sha256":lab.sha(Path(pb.__file__)),
            "warning":"Post-hoc diagnostic correction on the same outputs; not an independent replication. ARC explicit choice ignores explanation and output-format errors. GSM8K grading unchanged.",
            "models":{}}
    strict={};capability={}
    for name,record in models.items():
        if name not in {"base","answer","reasoning"}:raise ValueError("Unexpected model name")
        path=folder/(name+".raw.json")
        if lab.sha(path)!=record["raw_sha256"]:raise ValueError("Raw output hash mismatch: "+name)
        raw=lab.read(path)
        outputs=[{**r,"output_tokens":r.get("output_tokens_estimate")} for r in raw]
        strict[name]=pb.grade(suite,outputs)
        if pb.summarize(strict[name])!=record["scores"]:raise ValueError("Original score mismatch: "+name)
        capability[name]=pb.grade_capability(suite,outputs)
        report["models"][name]={"strict":pb.summarize(strict[name]),
            "explicit_choice":pb.summarize(capability[name]),
            "raw_sha256":record["raw_sha256"]}
    report["paired_strict"]={name:pb.paired(rows,strict["base"]) for name,rows in strict.items() if name!="base"}
    report["paired_explicit_choice"]={name:pb.paired(rows,capability["base"]) for name,rows in capability.items() if name!="base"}
    return report,capability

def main():
    p=argparse.ArgumentParser();p.add_argument("--audit",required=True);a=p.parse_args()
    if not a.audit.startswith("audit-") or not a.audit[6:].isalnum():raise ValueError("Invalid audit ID")
    folder=ROOT/"public_audits"/a.audit
    report,rows=regrade(folder)
    # Separate output path: never modify original report or raw outputs.
    target=folder/"regrade-v2";target.mkdir(exist_ok=True)
    for name,items in rows.items():lab.atomic(target/(name+".graded.json"),items)
    lab.atomic(target/"report.json",report)
    print(json.dumps(report,indent=2))
    print("Regrade saved to:",target/"report.json")
if __name__=="__main__":main()
