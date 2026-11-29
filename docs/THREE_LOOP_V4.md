# Three-loop grounded research alpha

V4 is a real experimental implementation of three narrow learning mechanisms, not evidence that open-ended recursive intelligence has been solved. It uses the existing Qwen2.5 0.5B MLX model and single-worker lock; V2 weights, registry and reports are preserved under the existing workspace.

## Model-level learning
A trusted procedural environment generates task instances with deterministic labels. The parent samples two answers per item; the curriculum selects intermediate-difficulty or failed examples, uses independent solver labels rather than unverified model responses, and mixes replay data. The matched-step control draws a balanced random subset from the same pool, receives identical source/replay examples, and trains from the same parent. The candidate must improve over parent and control on fresh unseen task structures, pass per-family regression checks and independently sampled confirmation, and avoid source-recall regression when applicable. Strict and format-tolerant accuracy are both recorded. These are narrow transfer tests, not broad reasoning benchmarks or secure external holdouts. No inference-time teacher or retrieval is available to the evaluated model.

## Research-level learning
The deterministic meta-policy learns which bounded curriculum recipes perform better against a matched-step control. It tries frontier, repair and balanced strategies, explores three weighted mixtures, and uses observed transfer delta and relative training time for future selection. Difficulty increases based on the preceding validated score. All policy choices and measured rewards persist. This is bounded hyperpolicy search, not autonomous invention of arbitrary algorithms or agent weight evolution. Equal training steps do not mean equal tokens or total compute. A separately randomized fixed-policy comparison is still required to establish the value of this meta-policy.

## Knowledge-level learning
An explicit import operation downloads the World Bank Country API snapshot and extracts factual capitalCity fields with source, retrieval time, attribution, and digests. World Bank terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets ; API documentation: https://datahelpdesk.worldbank.org/knowledgebase/articles/898590-country-api-queries . Review applicable dataset terms before importing or redistributing derived artifacts. Snapshot facts reflect the source and do not assert independent corroboration. The system probes the parent on a sample, prioritizes incorrect answers, trains on exact source labels and measures closed-book recall with alternate wording. Both arms receive the same facts, so any source-recall gain is not evidence that adaptive selection caused it; a no-source arm would be needed. Existing pretraining may already contain these facts. Promoted task/fact records are retained in a bounded replay bank. No unrestricted browsing, credentials, arbitrary agent code or cloud spending.

## Run on the existing Mac checkout
Stop existing sessions first. From the current clone:

    git fetch origin
    git switch research/three-loop-v4
    source prototype/.venv/bin/activate
    python -m unittest discover -s prototype/tests -v
    ./script/build_and_run.sh

The Fast Research page defaults to Grounded V4. Optionally import source knowledge after reviewing terms, enable Require imported external knowledge, and start one round with 24 steps and a 45-minute budget. Choose the V2 initial checkpoint only if you explicitly want to inherit it; clean V4 begins at the original base. Once a V4 champion exists, the next round resumes its adapter. Stop works via the shared supervisor. Existing V2 remains accessible with its separate registry.

CLI:

    python prototype/three_loop.py import-worldbank
    python prototype/three_loop.py run --rounds 1 --steps 24 --minutes 45 --require-knowledge
    python prototype/three_loop.py status
    python prototype/fast_research.py stop

Source import is optional; without it no external factual learning is claimed. Logs and artifacts live under prototype/state/fast_v2/grounded_v4 (or the bundled application equivalent). Do not delete the original workspace. Physical Mac training, source ingestion, export, independent broad benchmark and equal-compute verification remain release gates.

The procedural probe pool rejects duplicate prompt/answer pairs. Contract tests exercise two promoted generations with mock workers and preserve the existing V2 registry; this is not evidence of real MLX training success.

## Hardening changes

Screening and confirmation prompts are unique and disjoint within each round. The supervisor validates row identity and recomputes scores. Identical candidate/control training inputs use one run and cannot be promoted as an adaptive improvement. V4 champion, replay and policy history commit atomically in state.json; legacy V4 JSON files are read as migration inputs and retained. Incomplete reports are not finalized promotions. A fixed-seed exploratory audit (`python prototype/fast_research.py audit --grounded --seed 713041`) compares the promoted model against base and a verifiable control outside the promotion loop. It is not a hidden or broad benchmark. Public installer publishing remains gated; CI builds artifacts only.

Independent public evaluation is documented in [PUBLIC_BENCHMARKS.md](PUBLIC_BENCHMARKS.md). It is separate from curriculum selection and promotion.
