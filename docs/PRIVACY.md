# EvoCiv local data and privacy

EvoCiv stores cities, consultation history, experiment inputs and outputs,
worker logs, weights and checkpoints in the selected workspace. The default
installed location is `~/Library/Application Support/EvoCiv`. These files
are accessible to your macOS account and anyone who can read its backups.
The workspace is ordinary local storage. Protect it with your Mac’s access
controls and disk encryption.

Citizen consultation prompts and responses go to the local inference
process. **Remember this consultation locally** is off when opening a
profile. Turning it on allows the citizen to use up to three previous
saved consultations and retain up to 20. Use **Clear memory** in the
profile to remove saved consultations. Research council proposals and
votes are recorded locally as part of council history.

When you start an operation with missing inputs, it may contact Hugging
Face and its download providers for public models or benchmark files.
Those services receive normal network request information such as IP
address and requested model or dataset. EvoCiv’s default V7 download uses
anonymous access and pinned model revisions. Training and inference with
cached inputs run locally. The app sets Hugging Face and MLflow telemetry
opt-outs. User-shared logs may include local paths and experiment details.

Community exchange is manual. Export copies aggregate measurements, run
and protocol identifiers, counts and the report digest into a local JSON
file. Review it before sharing. An imported contribution is a size-limited
JSON record marked unverified. It cannot add a model, become a local
benchmark result or launch an experiment. No account, hosted leaderboard
or automatic contribution upload is part of this preview.
