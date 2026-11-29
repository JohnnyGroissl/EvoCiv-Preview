"""One local model process: probes or fixed evaluator; no model-generated code execution."""
import argparse
import json
from pathlib import Path
from grounded_audit import format_tolerant
from fast_data import normalize,score

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["probe","evaluate"])
    p.add_argument("--model",required=True);p.add_argument("--adapter")
    p.add_argument("--input",required=True);p.add_argument("--output",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--samples",type=int,default=2)
    a=p.parse_args()
    import mlx.core as mx
    from mlx_lm import load,generate
    from mlx_lm.sample_utils import make_sampler
    model,tok=load(a.model,**({"adapter_path":a.adapter} if a.adapter else {}))
    payload=json.loads(Path(a.input).read_text());rows=[]
    sampler=make_sampler(temp=.7 if a.mode=="probe" else 0)
    for i,r in enumerate(payload):
        prompt=tok.apply_chat_template([{"role":"user","content":r["prompt"]}],tokenize=False,add_generation_prompt=True)
        outputs=[]
        for k in range(a.samples if a.mode=="probe" else 1):
            mx.random.seed((a.seed+i*1009+k)%2147483647)
            outputs.append(generate(model,tok,prompt=prompt,max_tokens=40,sampler=sampler).strip())
        matches=[format_tolerant(x,r["answer"]) for x in outputs]
        if a.mode=="probe":
            rows.append({"id":r["id"],"correct_count":sum(matches),"samples":len(matches),"outputs":outputs})
        else:
            rows.append({**r,"output":outputs[0],"correct":matches[0],"strict":normalize(outputs[0])==normalize(r["answer"])})
        print(f"{a.mode}: {i+1}/{len(payload)}",flush=True)
    result=rows if a.mode=="probe" else {"rows":rows,"scores":score(rows),"strict":sum(r["strict"] for r in rows)/len(rows)}
    Path(a.output).write_text(json.dumps(result,indent=2))
if __name__=="__main__":main()
