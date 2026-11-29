# Independent public benchmark protocol (V5)

The research engine previously evaluated narrow procedural tasks. This adds a separately invoked local public-test evaluation with two externally authored task families. It cannot promote a checkpoint or supply the research scheduler with answers or scores.

## Sources

- GSM8K main test split: https://huggingface.co/datasets/openai/gsm8k (MIT; 1,319 records).
- ARC-Easy test split: https://huggingface.co/datasets/allenai/ai2_arc (CC-BY-SA-4.0; 2,376 records).

Dataset revisions and expected SHA-256 file digests are pinned in public_benchmark.py. Only the test files are downloaded by an explicit command. Preserve dataset attribution and applicable terms if redistributing questions, adapted data, or raw evidence. Test sets are public and may have been included in base-model pretraining. No claim of uncontaminated or frontier-level capability is supported.

## Run

From the existing clone, stop all research and activate the existing venv.

    git fetch origin
    git switch research/v5-independent-evaluation
    source prototype/.venv/bin/activate
    python -m unittest discover -s prototype/tests -v
    ./script/build_and_run.sh

Use Independent public evaluation in the Fast Research view: import datasets once, then choose 24 questions per dataset and compare. If no checkpoint exists, this tests base only. Switch to Legacy V2 to evaluate the V2 champion or Grounded V4 for the V4 champion.

CLI:

    python prototype/public_benchmark.py prepare
    python prototype/public_benchmark.py run --lineage base --count 24 --minutes 45
    python prototype/public_benchmark.py run --lineage v2 --count 24 --minutes 45
    python prototype/public_benchmark.py run --lineage v4 --count 24 --minutes 45
    python prototype/public_benchmark.py status

The import requires network access; inference runs locally and sequentially. The environment needs PyArrow, available in the existing MLflow runtime. No paid API, cloud GPU or teacher. Reuse seed 713041 and the same sample size and evaluator code for longitudinal comparisons. The run budget is a deadline, not a throughput guarantee.

## Interpretation

The model receives questions and generation limits only. The supervisor independently scores final numeric values and exact multiple-choice letters; unparseable outputs are counted as failures and reported. Both weights receive identical prompts and generation limits. Per-family accuracy, Wilson intervals, paired wins/losses and two-sided exact paired p-values are recorded. Token counts are tokenizer-derived approximations; elapsed generation time excludes load and scoring. No combined IQ or frontier-model score is calculated.

The default 24 questions per domain is an inexpensive smoke test with wide uncertainty. For scientific evidence, preregister a larger sample and freeze the protocol, test multiple independently trained seeds and report all outcomes. Do not tune the model or promotion gate against the public test questions or results; reserve an independent final holdout for later work. These custom zero-shot prompts and small subsets are not official benchmark leaderboard scores.

Artifacts are stored under fast_v2/public_benchmark, outside the research replay pool. State and weights are not modified. Reports may be incomplete when stopped or timed out; only complete comparisons have paired results. Tests verify parsing, subset reproducibility, matching, uncertainty and fail-closed scoring, not actual MLX performance or successful external downloads.
