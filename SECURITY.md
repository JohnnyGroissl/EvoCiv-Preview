# Security policy

EvoCiv is experimental software. The development preview receives best-effort security fixes; no production support SLA is offered.

## Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/JohnnyGroissl/EvoCiv-Preview/security/advisories/new) when enabled (Security → Report a vulnerability). If unavailable, contact a maintainer privately through a channel agreed with them; do not post exploit details, credentials or private logs publicly. Include affected revision, impact, minimal reproduction, and suggested mitigation if available. Avoid testing other users' machines or services without permission.

## Security boundaries

The Fast Research supervisor accepts fixed recipe names, not shell code from models. Training and evaluation are separate processes, but not yet isolated OS security principals. Local users can inspect and modify their workspaces; hash verification does not establish authenticity against a malicious local administrator.

Do not give research agents credentials, unrestricted network access, filesystem access to secrets, or authority over evaluation gates. No remote execution or automatic cloud spending is supported in the current preview. Treat all external model weights, datasets and dependencies as untrusted inputs.

Report suspected data leakage or benchmark contamination as research integrity issues, privately if they contain sensitive material.

See [local data and privacy](docs/PRIVACY.md) for storage, network access and
contribution handling. Use [signed release verification](docs/MACOS_RELEASE.md)
before installing a distributed macOS package.
