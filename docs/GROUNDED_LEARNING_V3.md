# Grounded learning V3 — research plan and diagnostic gate

The first physical run reported one promoted language-curriculum candidate. It does not demonstrate general intelligence gains or effective autonomous research. The displayed advisor outputs were not valid recipe names. The V2 fallback can select the experiment independently of the model.

## Diagnostic before additional training

Run from the existing clone with its existing state (do not delete or move the checkpoint):

    git fetch origin
    git switch research/grounded-learning-v3
    source prototype/.venv/bin/activate
    python prototype/grounded_audit.py run --cases 48 --samples 4 --minutes 45

The audit does not train or promote anything. It verifies base/champion file hashes, reads existing prediction records, measures the fraction of valid advisor votes, and evaluates base, champion and original control (when verifiable) on identical fresh task structures. It records strict greedy accuracy, conservative format-tolerant greedy accuracy, and the fraction of questions with a correct answer in four stochastic samples. These are exploratory measures; the parser can miss correct verbose answers and a four-sample estimate does not prove a changed capability boundary. Retain raw evidence. Do not reuse this suite as training data or tune on its answers.

## Proposed next learning system

1. Ground each new training task in a trusted deterministic generator or external licensed data. Permit bounded declarative problem descriptions; no arbitrary agent-supplied code execution.
2. Use a fixed verifier to score solutions, not the target model's own judgment. For mathematical tasks, generate both a mechanically correct solution and validated intermediate states where possible.
3. Probe learner difficulty; select tasks at the frontier of success rather than repeating easy questions or flooding it with impossible ones.
4. Sample alternative solution attempts; retain only verified results. When the learner fails all attempts, use an independent solver to supply a demonstration rather than teaching its guesses as truth.
5. Keep a replay mixture of earlier skills and licensed general data. A generated task is not automatically novel knowledge.
6. Compare equal-budget adaptive verified learning vs ordinary supervised training, random curriculum, and no-update baseline. Track generation/training/evaluation tokens and time; cap all compute. Keep teacher-assisted experiments separate from self-play.
7. Measure transfer on unseen problem structures and independent public benchmark suites, compare greedy and sampling performance with identical prompts and budgets, and preserve original weights and all failed runs.
8. Only after replicated evidence, add private advisor adapters, verified teaching, and selection. A larger research planner may assist but must not be available to the evaluated target at inference.

## Relevant evidence

- STaR (2022): https://arxiv.org/abs/2203.14465
- Absolute Zero Reasoner (2025): https://arxiv.org/abs/2505.03335
- rStar-Math (2025): https://arxiv.org/abs/2501.04519
- Limits of RLVR (2025): https://arxiv.org/abs/2504.13837
- Recursive-data model collapse (2024): https://doi.org/10.1038/s41586-024-07566-y

These studies motivate controlled research, not a promise that a 0.5B model will reach frontier intelligence. This branch adds the diagnostic, not an implementation of all proposed learning methods.
