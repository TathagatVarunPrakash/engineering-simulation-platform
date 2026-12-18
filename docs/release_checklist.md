# Release Checklist

Walk this list before tagging / publishing any release, including the
first push to GitHub. Check items off in the release PR or tag message —
do not commit a half-checked copy of this file as "done".

## Code and tests

- [ ] Backend test suite green: `pytest` from repo root.
- [ ] Frontend builds: `cd apps/web && npm run build`.
- [ ] Desktop stub compiles: `python -m py_compile apps/desktop/main.py`
      (and, if PySide6 is available, launches and shuts down cleanly).
- [ ] README demo workflow (`Polymer_Benchmark_01`) run end to end on a
      clean checkout / fresh `data/` directory.
- [ ] Sample data regenerated and unchanged (or changes intentional and
      committed): `python scripts/generate_sample_data.py`, then check
      `git status`.
- [ ] No debug prints, commented-out code blocks, or TODOs without an
      owner/issue reference in shipped code.

## Documentation

- [ ] README quickstart verified on Linux and Windows PowerShell paths
      (commands copy-paste clean).
- [ ] API contract (`docs/architecture/api_contract.md`) matches the
      implemented endpoints.
- [ ] Database schema doc matches the models.
- [ ] Decision log updated for any significant change since last release.
- [ ] Requirements spec: new/changed behaviour has requirement IDs;
      limitations still accurate.
- [ ] Version number bumped consistently (README, package metadata,
      frontend `package.json` if applicable).
- [ ] Changelog / release notes drafted: features, fixes, breaking
      changes, known limitations.

## Safety and scope

- [ ] No content outside the benign-materials scope (polymers, silicone,
      epoxy, thermoplastics) has crept into code, docs or sample data.
- [ ] Example material values still clearly labelled illustrative.
- [ ] No user-expression evaluation anywhere (Monte Carlo forms remain
      the fixed safe set).
- [ ] Upload handling still size-bounded and defensive; error responses
      leak no stack traces or server paths.

## Repository hygiene

- [ ] `git status` clean except intended release changes.
- [ ] No `.env`, databases (`*.db`, `*.sqlite*`), `data/`, uploads,
      `node_modules/`, `dist/`, `.venv/` or `__pycache__/` tracked —
      `.gitignore` covers them and `git ls-files` confirms none slipped in.
- [ ] No secrets, tokens, personal paths or private data in code, docs,
      commit messages or sample data.
- [ ] Licence file present and intended (add before first public push).
- [ ] README GitHub placeholder replaced with the real repository URL
      once pushed.

## Release mechanics

- [ ] Tag created (`vX.Y.Z`) on the exact commit that passed the checks
      above.
- [ ] Release notes published with the tag; known limitations stated.
- [ ] Fresh-clone smoke test from the tagged commit: quickstart +
      demo workflow, on at least one OS.
