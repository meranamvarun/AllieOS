# AllieOS developer harness

This adapts the local harness shared by her2_pathology, ai-pathology-recreate-paper,
llm_paper_analysis and ppt_maker_pathology. It uses Python 3.11+ and the standard
library. It works independently of the neighboring repositories.

Run from the repository root. On Windows replace `python3 harness/harness.py`
with `.\harness\run.cmd`. The launcher checks the Python launcher and PATH,
then a local pgAdmin Python if available. Set ALLIEOS_PYTHON to choose an
executable explicitly. Git and Bash are required for full verification.

~~~sh
python3 harness/harness.py status
python3 harness/harness.py check
python3 harness/harness.py verify
~~~

## Project guidance

Edit CLAUDE.md for architecture and harness/PLAYBOOK.md for short reusable rules.
Use `python3 harness/harness.py sync` to render AGENTS.md. Keep rule IDs stable
so earlier notes stay meaningful. Check rejects a stale copy, duplicate rule
IDs, an oversized playbook, invalid profile references, missing component
installers or release metadata and invalid local records.

CI runs the checks and both test suites. The optional .githooks/pre-commit
uses the staged versions of the three guidance files. Run
`python3 harness/harness.py check --staged` after staging them to try it.
To opt in, check your current hooks path first. If you have no custom hooks,
make the pre-commit file executable on Linux and run
`git config --local core.hooksPath .githooks`. No Git configuration is
changed by the harness.

## Verification

Verify also runs the harness and application tests, checks Git whitespace,
checks the embedded source against the checkout, parses the shell scripts,
and verifies the standalone builder without root. It never installs packages
or runs a privileged image build. Use [Linux acceptance checks](../docs/ISO_VALIDATION.md)
for the actual image. A green portable run cannot establish bootability.

For a stale bundle, run `python3 scripts/bundle-live.py`, verify it with
`bash build/AllieOS-Build.sh --verify`, then copy it to the repository root.
The harness, local sessions, hooks and agent guides are excluded from the
standalone payload. New application files must appear in the Git file list
or the builder's explicit source list before packaging.

## Feedback loop

Record only short, synthetic, non-sensitive observations. No transcript,
token history or sibling project sessions are read. Local JSON stays under
harness/sessions/ and is ignored by Git. The identifier check is a heuristic.
Avoid names, medical details, credentials, paths to personal files and logs.

~~~sh
python3 harness/harness.py retro --session build-check --task-type image --task "Check the ISO recipe" --outcome partial --score 3 --checks "Shell syntax and fixture tests" --handoff "Boot the new image offline in QEMU" --lesson "reliability | Require a boot marker | A timeout can hide a stalled guest" --helped Q4,C1 --dry-run
python3 harness/harness.py report
python3 harness/harness.py consolidate
~~~

Remove `--dry-run` to save. Use an explicit session ID to update a note.
A reviewer can supply `rate build-check 4 --note "Checked on Linux"`.
Reports prefer reviewer scores. Review lessons after five sessions, promote
repeated findings into tests or the playbook, run sync and check, then use
`consolidate --done` to archive reviewed notes locally. Nothing is committed,
published, or added to the playbook automatically.
