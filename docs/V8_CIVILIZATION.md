# EvoCiv V8 — Living Civilization (0.3.0 preview)

EvoCiv opens a local research campus powered by real V7 experiments. It is an
interactive research application, not a claim of AGI, independent agent
consciousness, or successful recursive self-improvement.

## Start using it

Follow the [GitHub source build](../README.md#build-the-mac-app) on
Apple Silicon. Stop any active experiment before rebuilding. If you already
have a workspace, back it up before switching versions.

On the first screen, choose a name, visual theme and default session limit
(15, 45 or 90 minutes). Founding creates a separate city.json under
v7_foundation/civilization_v8. It does not modify or migrate earlier model
checkpoints, public benchmarks, or research reports.

## Campus and citizens

The five districts represent actual research functions: laboratory (controlled
learning), academy (school), workshop (repair), observatory (ordering audit)
and press/archives (public evaluation and evidence). The core reflects whether
the local engine is occupied. No decorative activity is counted as research.

Five durable named role identities have their own mandates and optional
consultation history. They use real local SmolLM3 inference, initially sharing
the foundation model. You can assign a verified compatible experimental
adapter to an identity. A name or memory alone does not establish a distinct
trained model. Consultations are user-directed; saved notes are opt-in, and
can be cleared. A generated answer is not a verified finding.

The research council runs Atlas, Lyra and Veritas sequentially within one
shared engine lock and a five-minute deadline. The evaluator reviews earlier
proposals. A majority of valid explicit votes can recommend an allowlisted
experiment, but only the user can configure and launch it. There is no
arbitrary shell execution or automatic checkpoint promotion. Council records
are stored locally; unsuccessful and incomplete sessions are not hidden.

## Progress and research

The guided Next Experiment button chooses a small, finite experiment from
available prerequisites. It asks for confirmation before starting. The expert
Research page retains the full V7 controls. Qualification and learning can
require initial model downloads. The current training path uses SmolLM3-3B.
V7 evaluation and retention gates are unchanged.

Milestones are derived from existing completed reports and actual accepted
school descendants, not elapsed time or fabricated experience points. The
Lineages page shows recorded generation attempts and acceptance decisions.
The research journal uses actual reports, including negative results. The
reporter identity can discuss these reports, but its output is advisory.

## Community

The Community page exports a completed run's aggregate scores, protocol,
counts and original report digest as a JSON contribution file. It intentionally
omits prompts, outputs, adapter files, citizen notes and filesystem paths.
You can exchange the file manually and import it into another local city.
Imports are schema-validated, size-limited and deduplicated, and remain
unverified. A hash is not independent reproduction. Nothing is uploaded.

A public exchange, teams, cross-device synchronization, shared checkpoints,
and a reproducibility-based leaderboard require hosted infrastructure,
moderation, reproducibility controls and separate release authorization.
This preview does not provide them. Full Windows and Linux training support
is also not implemented: the current native engine requires Apple Silicon.

## Community preview

Community members build locally from the GitHub source and can contribute
through [issues and pull requests](../CONTRIBUTING.md). The
[macOS packaging guide](MACOS_RELEASE.md) is for maintainers preparing a
prebuilt installer.
See [privacy and local data](PRIVACY.md) for consultation memory, network
access and data sharing.
