# ADR 0003 — A private, append-only registry for M1

Status — implemented locally, pending owner review.

The owner needs to compare exact research versions without giving the cockpit or a future worker authority to write mathematical records. Use a separate CLI and the Python standard library SQLite driver. Store raw file bytes and canonical JSON objects under SHA-256 digests with a separate object kind. Verify digests on reads. A catalog names one campaign and source commit and pins every artifact version. New captures can point to an earlier catalog. No updates or deletes are exposed by the CLI.

The operator selects a trusted local Git repository and executable. Read regular files at a full Git commit into a temporary directory, reject symlinks and submodules, disable Git transport and run the existing MathHarness status adapter there. Copy no worktree changes. A source tree with over 10,000 files or 128 MiB of blobs needs another strategy. No project build, project checker or agent runs. *(Until 28 December 2026 a capture could add a bounded replay of one witness of the pilot project. That served one project only and left the program.)*

Record the declared MathHarness revision separately from the observed version and launcher digest. This does not authenticate the executable. Retain the source commit, reviewed artifact selection and historical unknowns. Keep proof edges from the snapshot separate from source-attributed discovery inputs. Preserve unknown relationships as unknown.

The local OS account is the trust boundary. Read handles use SQLite read-only mode. Writes require an explicit operator command. Hashes detect inconsistent bytes. They do not authenticate authors or defend against someone replacing the database. Keep registry files outside the static directory. Never give workers access to this store. The existing HTTP application has no registry routes.

A frozen private dossier pins the rendered bytes and assessment set. Review and public exports use a separate manifest compiled from an explicit allowlist. Confidential source review, consent, licensing and release approval remain human decisions. No transport or publication mechanism exists. Multi-user access, signed decisions and independent review authentication remain later work.
