# Community preview release checklist

## Source release

- Confirm the exact `main` commit and a fresh checkout build. Run the Python
  contract suite on 3.11 and verify the SwiftUI build on Apple Silicon.
- Confirm the repository contains code, documentation and notices intended
  for public review. Inspect history, commit identities, issues, PRs, wikis,
  Actions logs and artifacts, release assets, and attachments before a
  visibility change. Keep development workspaces and research exports offline.
- Run a redacted secret scan over the intended Git refs and a separate scan
  of the release tree. Review findings and licenses before publishing.
- Review the README, issue forms, contribution paths, security policy, and
  code of conduct from the contributor’s perspective. Enable private
  vulnerability reporting and available repository security features.
- Review the draft GitHub release and attachment list. Source ZIP and tarball
  archives come from the tagged commit. The maintainer approves visibility
  and release publication separately.

## Optional macOS installer

- Review [third-party notices](../THIRD_PARTY_NOTICES.md) and the exact
  installed runtime inventory. Check redistribution terms and matching source
  availability for bundled native libraries, including GNU runtime libraries
  and embedded image codecs. Keep model weights and benchmarks as separate
  first-use downloads.
- Test the candidate through macOS Installer and across the supported system
  range. Confirm fresh installation, upgrade, local data preservation, first
  launch, bounded MLX training and Stop, and keyboard and accessibility paths.
- For default Gatekeeper acceptance, run the Developer ID and notarization
  workflow in the [packaging guide](MACOS_RELEASE.md). Compute the SHA-256
  checksum over the final package. Keep unsigned local QA builds clearly
  labeled and separate from any approved public release assets.

## Research artifacts

A release can contain source code without including model weights, adapters,
or datasets. Review each separately distributed research artifact for
provenance, releases/terms, attribution, hidden test material, and
independent evidence. Report negative and inconclusive results alongside
successful runs. See the [experiment reporting guide](EXPERIMENT_REPORTING.md).
