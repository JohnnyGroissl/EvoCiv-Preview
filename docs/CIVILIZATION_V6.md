# V6 civilization experiment

Two persistent specialists (reasoner: calculation/state/planning; linguist: ordering/strings/rules) train separate LoRA adapters from their previous accepted weights. Each probes its own weaknesses to choose training tasks and retains a private replay bank. Each must improve on two fresh disjoint specialist suites before selection. They share the same immutable 0.5B base and execute sequentially. A separate student starts from the base or an explicitly selected V4 champion. Its accepted weights, private specialists and bounded replay bank commit atomically after an epoch.

## Verified teaching experiment

The student attempts a fresh task pool. Accepted specialists attempt their own domains. Only cases the student failed and a specialist solved are eligible. Canonical labels come from trusted procedural solvers; the original specialist answer is recorded and rechecked. Each selected lesson is paired with a distinct student failure of the same family and difficulty randomly sampled from the remaining student failures (which may include other specialist-solvable cases). Both arms receive equal record counts, common replay, same starting adapter and training steps. If fewer than six matched pairs exist, skip student training rather than invent a result. The student must beat its parent and control on separate procedural screening and confirmation suites. Previous successful lessons may be replayed. V2/V4 state and public evaluation data are untouched.

This tests whether peer-selected curricula offer value relative to a matched solver-labeled baseline. It is not proof of novel discoveries or reasoning-trace distillation; solver labels are used in both arms. The specialist and teaching stages consume extra inference/training compute. Total compute is not matched, and record/token counts may differ despite matched steps and record counts. A fixed-policy equal-total-compute ablation and multiple independent seeds remain necessary. No autonomous algorithm writing, agent reproduction or broad frontier capability claim.

## Run

    git fetch origin
    git switch research/civilization-v6
    source prototype/.venv/bin/activate
    python -m unittest discover -s prototype/tests -v
    ./script/build_and_run.sh

Use the Research civilization panel, one epoch, 24 steps and a 90-minute deadline. Initializing from V4 is optional and applies only on the first run. Alternatively:

    python prototype/civilization.py run --epochs 1 --steps 24 --minutes 90
    python prototype/civilization.py status
    python prototype/fast_research.py stop

After the first accepted student, compare with the original base:

    python prototype/public_benchmark.py prepare
    python prototype/public_benchmark.py run --lineage civilization --count 24 --minutes 45

Export is available through fast_research.py export --civilization; export/reload equivalence remains unverified. Reports and checkpoints are under fast_v2/civilization_v6. No cloud GPU or paid API. Physical runtime and memory use are unverified. The deadline may interrupt an epoch; incomplete reports do not establish promotion.

## Controlled efficiency trial

Use the separate [compute trial](COMPUTE_TRIAL.md) to measure whether specialists add value relative to ordinary adaptive training when both arms receive the same allocated wall-clock time. The live civilization registry is not changed by this experiment.

## Heritable research strategies

Each specialist has a bounded genome controlling curriculum priority, difficulty and private replay allocation. Each candidate child resumes its incumbent's adapter, inherits the genome with at most one field mutated, and competes against that incumbent on the same screening and confirmation cases. Only a confirmed improvement changes the accepted adapter and genome. All completed child trials record parent, policy, mutation, developmental fitness and acceptance, even on rejection. The policy explores unseen neighboring genomes and then uses a simple UCB-style rule over local trial history. Frontier uses two sampled answers per task and rechecks them. Other strategies use greedy evidence. This is bounded asexual reproduction/selection, not unlimited population growth, crossbreeding, or autonomous algorithm invention. Older registries remain readable; pre-genome checkpoints start with the default genome. Fitness is noisy and may be confounded by changing parents and task distributions. Equal-budget comparisons remain essential.
