## AllieOS development playbook

- T1 Start with the user request, relevant files and Git status. Preserve unrelated work. Use the harness status command for a quick readiness check.
- T2 Inspect the build template and source files instead of reading the generated base64 payload or multi-gigabyte images into context.
- Q1 Use synthetic records. Keep real identifiers, case content, credentials and raw logs out of examples and session reviews.
- Q2 Check that edition packages, registered installers and both SBOM formats agree. Preserve the default Complete edition and the loopback archive boundary.
- Q3 For workflow changes, exercise stale versions, access checks, audit integrity and recovery where relevant. For desktop changes, distinguish offscreen checks from a KDE login.
- Q4 Run python3 harness/harness.py sync after editing guidance. Regenerate the standalone builder after changing bundled sources and run python3 harness/harness.py verify.
- C1 Report which tests ran and what remains unverified. Separate portable checks from Linux package resolution, live boot, offline installation and hardware testing.
- C2 Use a short local retro for reusable lessons or unfinished work. Review recurring lessons with consolidate before changing playbook rules. Never include private session notes in releases.
