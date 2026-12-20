# Security policy

Security fixes target the latest 0.1.x release. Treat the CLI as a tool for trusted local collaborators.

## Report privately

Use the repository's **Security → Report a vulnerability** option if available. If private reporting is unavailable, open an issue asking for a private contact channel without disclosing the vulnerability. Include reproduction details only in a private channel. Never send live credentials, machine-specific paths, database dumps or customer data.

## Boundaries

- The SQLite board contains plaintext. Its directory is created with mode 0700 where supported. Do not put it on a shared drive or grant other users access. Review Git status before pushing. Forced staging can override ignore rules.
- Anyone with access to the board can change it, assume an agent ID or inspect hidden round data. Blind rounds prevent premature disclosure through normal commands. They provide no authentication or protection against a hostile process.
- Gate commands are explicitly supplied argument lists. The runner does not interpret shell strings, and it stores neither arguments nor process output. Commands run with the caller's environment, filesystem access and network permissions. Only run trusted commands in trusted checkouts. Timeouts apply to the direct child and may leave descendants running.
- Check names are operator-defined. A local pass alone cannot enforce merge policy. Require protected branches and separate CI for security-critical work. The runner checks Git cleanliness before and after each command, without sandboxing the working tree.
- Treat generated briefs as untrusted text. Notes, decisions and branch names may contain instructions, mentions or confidential data. Inspect the content before sharing it with an agent or service. Never put secrets into CLI arguments, which can enter process listings and shell history.
- Built-in adapters produce local output. No automatic upload, analytics or remote model calls are included.
