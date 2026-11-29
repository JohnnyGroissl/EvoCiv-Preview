# Third-party notices

EvoCiv’s Apache-2.0 license covers EvoCiv’s original source. Third-party
runtime code, data and models retain their own licenses.

## Bundled runtime

The macOS package contains CPython 3.11.18 from Astral’s
[20261124 Apple Silicon release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124).
The Python standard library has its own PSF license and incorporated notices.
The app includes the upstream distribution’s license collection in
`Contents/Resources/ThirdParty/python-build-standalone-20261124`. That
collection covers multiple platforms and includes components outside this
app’s specific runtime. The package records the exact archive SHA-256.

The installer lock gives exact versions and SHA-256 hashes for the wheels.
The installed `Contents/Resources/runtime-inventory.json` records distribution
metadata, retained notices and the paths of shipped Mach-O code. Files under
Python’s site-packages retain the wheel authors’ license and notice texts.
`Contents/Resources/ThirdParty` also carries additional upstream notices for
[Flask-CORS 6.0.5](https://github.com/corydolphin/flask-cors/tree/6.0.5),
[SentencePiece 0.2.3](https://github.com/google/sentencepiece/tree/v0.2.3) and
[Tokenizers 0.23.3](https://github.com/huggingface/tokenizers/tree/v0.23.3).

- [MLX and MLX Metal 0.32.4](https://github.com/ml-explore/mlx/tree/v0.32.4)
  and [MLX-LM 0.32.2](https://github.com/ml-explore/mlx-lm/tree/v0.32.2)
  carry MIT licenses.
- [MLflow 3.18.0](https://github.com/mlflow/mlflow/tree/v3.18.0) and
  [PyArrow 26.0.1](https://github.com/apache/arrow) carry Apache-2.0 notices.
  Both include third-party code. Refer to the retained wheel notices for details.
- [Certifi](https://pypi.org/project/certifi/2026.11.20/) distributes Mozilla’s
  CA bundle under MPL-2.0. The exact Certifi source is available from the
  linked release and its license is retained in the wheel.

Before a public binary release, confirm redistribution and any source
availability requirements for vendored libraries across the exact native
payload. A wheel metadata field or notice filename alone cannot resolve
a bundled library’s obligations.

## Models downloaded after installation

| V7 foundation | MLX conversion at the default revision | Upstream model |
| --- | --- | --- |
| SmolLM3-3B | [d3a7e05](https://huggingface.co/mlx-community/SmolLM3-3B-4bit/tree/d3a7e0594d6642dbcfb7d149bed8b0bdf49f95ce) | [Hugging Face SmolLM3-3B](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) |
| Qwen2.5-0.5B-Instruct | [a5339a4](https://huggingface.co/mlx-community/Qwen2.5-0.5B-Instruct-4bit/tree/a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3) | [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) |
| Qwen2.5-1.5B-Instruct | [8b40312](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677) | [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) |

The base model publishers list these three as Apache-2.0. The older,
non-default Qwen2.5-3B option for source CLI research uses separate Qwen
terms. The package contains no model weights. If distributing a model
or adapter independently, review its exact base and conversion terms,
preserve required notices, identify modifications and record provenance.

## Optional evaluation datasets

- [OpenAI GSM8K](https://huggingface.co/datasets/openai/gsm8k), MIT.
- [AI2 ARC-Easy](https://huggingface.co/datasets/allenai/ai2_arc), CC-BY-SA-4.0.

EvoCiv downloads these optional benchmark datasets on request. The package
includes no benchmark data or model weights. The evaluation code records
pinned revisions and hashes. Raw reports may include source material.
Preserve attribution and applicable license terms when redistributing it.
