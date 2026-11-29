# Civilization vs adaptive single learner: controlled compute trial

This is a practical ablation of the civilization architecture, not a claim of measured equal FLOPs. Both arms start from identical base weights, or the same explicitly chosen accepted V4 adapter. The civilization starts with no pre-trained private specialists, eliminating hidden prior specialist compute. Each arm gets a separate deadline of equal duration on one local Mac. Run order is randomized from the recorded training seed. Setup and final evaluation receive separate time limits.

The baseline uses the same procedural environments, solver labels, model, LoRA settings, per-update training steps and replay concept. It probes its own failures, prioritizes difficult tasks, and retains updates only after two independent checks. It may complete more update attempts than the civilization because it has no specialist or teaching overhead. The baseline does not receive a larger teacher. These are two complete policies, not an isolated test of any one teaching heuristic.

The civilization uses V6 private specialists, verified peer-selected lessons, matched-step controls, and student promotion. It receives no pre-existing live civilization state. Both arms write only under fast_v2/compute_trials/trial-... . Each completed epoch commits locally, incomplete epochs never supply the final model. The stop flag stops the full experiment; arm timeout ends only that arm. A terminated worker may incur a few additional seconds of cleanup time, which is included in the reported realized time.

After both arms finish, a new 108-question procedural suite is generated (96 transfer cases and 12 legacy cases), excluding exact prompts from earlier trial training, probes, and evaluations. All three models are evaluated with the same questions and scoring. This does not exclude semantically equivalent templates, public pretraining overlap, or every past prompt from an inherited V4 checkpoint. The report includes per-family accuracy, strict scoring, paired wins/losses and one-sided exact paired p-values, completed epochs, accepted updates, actual elapsed seconds and model provenance. No results are fed into training or live promotion. A completed trial where neither arm learned is still informative about the allocated budget but is not evidence of superior RSI.

## Run on the existing Mac

    git fetch origin
    git switch research/civilization-compute-trial
    source prototype/.venv/bin/activate
    python -m unittest discover -s prototype/tests -v
    ./script/build_and_run.sh

Open the Civilization efficiency experiment panel. Start with 30 minutes per arm and 24 steps per update. The final evaluation receives 15 additional minutes; model setup has its own 10-minute cap. The allocation is a limit, not a speed guarantee.

CLI:

    python prototype/compute_trial.py run --arm-minutes 30 --eval-minutes 15 --steps 24 --seed 1729
    python prototype/compute_trial.py status
    python prototype/fast_research.py stop

Add --inherit-v4 only if you intend to start both arms from the same V4 champion. Use distinct preregistered seeds and report all outcomes, including failures. Run on an idle machine, preferably connected to power, and alternate arm order across repetitions. Wall-clock time can be affected by thermal state, system load, I/O and training/inference balance. No paid compute. Independent public benchmarks and physical runtime measurements remain necessary for broader conclusions.

Protocol v2 includes heritable specialist curriculum policy mutations. Do not pool v1 and v2 results as one policy. Compare identical protocol versions across seeds.
