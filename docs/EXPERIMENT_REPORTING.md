# Reproducible experiment reporting

Include:

- Hypothesis, expected mechanism and preregistered success/failure criteria.
- Parent model identifier, immutable revision, adapter hash, engine commit and dependency versions.
- Dataset recipe, sources, licenses, split hashes, training seed, hyperparameters, prompt template.
- Hardware, OS, wall-clock, training and inference tokens, peak memory, power/compute proxy if available, and failed runs.
- Candidate vs parent and control on identical cases; raw per-example evidence where safe; effect sizes, uncertainty, regressions and limitations.
- Separate selection/development tests from a final independent held-out evaluation. Do not disclose private holdout answer keys.
- State whether equal steps, equal tokens or equal total compute was enforced; never conflate them.
- Provide instructions for independent replication, artifact manifests and known reasons a result might fail.

Use verified, provisional, hypothesis, failed or blocked classifications. Never imply broad intelligence from the current synthetic screening tasks.
