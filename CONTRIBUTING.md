# Contributing to EvoCiv

EvoCiv welcomes software, research and documentation contributions. The Python tests cover research protocols and data generation on a standard Python 3.11 installation. You can test the native interface on Apple Silicon without starting a training job.

1. Open a [GitHub issue](https://github.com/JohnnyGroissl/EvoCiv-Preview/issues) describing the problem, hypothesis or change.
2. Fork the repo and branch from `main` for V8.2 changes. Keep the patch focused.
3. Install Python 3.11 and run `python -m unittest discover -s prototype/tests -v`. For the native app and MLX, follow the [source build steps](README.md#build-the-mac-app).
4. For Mac runtime changes, report OS, chip, memory, exact model revision, command, results and failures.
5. Open a pull request and explain scope, verification, performance impact and any new dependencies or permissions.

Never submit secrets, personal data, private model prompts, unlicensed datasets, or evaluation answers intended to stay hidden. Do not upload large checkpoints to Git; use reviewed artifact hosting. Do not execute untrusted model-generated commands.

## Research contributions

Use the [experiment reporting guide](docs/EXPERIMENT_REPORTING.md). Report unsuccessful experiments as well as improvements. Compare against parent and appropriate controls, distinguish matched steps from matched compute, and document any changes to evaluation. No promotion or leaderboard claim based only on training loss.

## Licensing

By submitting a contribution you represent that you have the right to submit it under Apache-2.0. Preserve third-party notices and identify copied or generated material that requires review. Contributions are not automatically accepted; maintainers review scientific validity, security, cost and maintainability.

## Local development

Python contract tests run without MLX. Actual model training requires Apple Silicon and installed MLX dependencies. See the [source setup](README.md#build-the-mac-app). Do not run costly external jobs unless explicitly authorized.
