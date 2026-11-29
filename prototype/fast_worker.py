"""Fixed MLX worker. No arbitrary code or shell commands from agent output."""
import argparse
import json
from pathlib import Path
from fast_data import normalize, score

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode", choices=["evaluate","advise","chat"])
    p.add_argument("--model", required=True)
    p.add_argument("--adapter")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    a=p.parse_args()
    from mlx_lm import load, generate
    from mlx_lm.sample_utils import make_sampler
    kwargs={"adapter_path":a.adapter} if a.adapter else {}
    model, tokenizer=load(a.model, **kwargs)
    sampler=make_sampler(temp=0.0)
    def ask(messages, n):
        prompt=tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return generate(model,tokenizer,prompt=prompt,max_tokens=n,sampler=sampler).strip()
    payload=json.loads(Path(a.input).read_text())
    if a.mode=="evaluate":
        rows=[]
        for i,r in enumerate(payload):
            output=ask([{"role":"user","content":r["prompt"]}],24)
            rows.append({**r,"output":output,"correct":normalize(output)==normalize(r["answer"])})
            print(f"Evaluated {i+1}/{len(payload)}",flush=True)
        result={"scores":score(rows),"rows":rows}
    elif a.mode=="advise":
        result=[]
        for r in payload:
            output=ask([{"role":"system","content":"You are a research advisor. Select one recipe: reasoning, language, transfer. Reply with only its name."},
                        {"role":"user","content":r["prompt"]}],16)
            result.append({"agent":r["agent"],"output":output})
    else:
        result={"answer":ask([{"role":"user","content":payload["prompt"]}],128)}
    Path(a.output).write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
