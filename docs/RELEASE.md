# Release Process

Lehraz Atlas Free **`v2.0.0b14`** is published on [GitHub Releases](https://github.com/raazlehra/lehraz-atlas/releases) under the renamed `raazlehra/lehraz-atlas` repository (documented across [the compatibility plan](LEHRAZ_ATLAS_PHASE1.md), [Go intelligence](B14_GO_INTELLIGENCE.md), and [configuration intelligence](B14_CONFIG_INTELLIGENCE.md)). Historical release records below retain their original RepoMind names and hashes; do not rebuild or replace published assets.

## Current published public beta: v2.0.0b14 (2026-12-09)

[Lehraz Atlas Free v2.0.0b14 — Public Beta](https://github.com/raazlehra/lehraz-atlas/releases/tag/v2.0.0b14) was published on December 9, 2026 as a GitHub prerelease. Its annotated tag points to merged main commit `256209b779a8c387d6a8a665271f66f3418439d4`. [Post-merge CI](https://github.com/raazlehra/lehraz-atlas/actions/runs/48363483247) passed all five required jobs. Published assets:

- [Wheel](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b14/repomind-2.0.0b14-py3-none-any.whl) - SHA-256 `78543f62ca09604fa09e6ca833f94c40e4cbba5241ee0f2f612fbd7e775ea83e`
- [Source distribution](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b14/repomind-2.0.0b14.tar.gz) - SHA-256 `84e1c064381db56958d83a5858e105a10e3aea322f3979b27503d7ee3f8870f3`
- [SHA256SUMS.txt](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b14/SHA256SUMS.txt)

## Historical published b13 (2026-11-15)

[RepoMind v2.0.0b13](https://github.com/raazlehra/lehraz-atlas/releases/tag/v2.0.0b13) was published on November 15, 2026 as a GitHub
prerelease. Its annotated tag points to merged main commit
`fcd9c08ee6f94df2c067abf7b8d4bba723804a1b`.
[Post-merge CI](https://github.com/raazlehra/lehraz-atlas/actions/runs/43707122224) passed
all five required jobs. Published assets:

- [Wheel](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b13/repomind-2.0.0b13-py3-none-any.whl) - SHA-256 `6152d1fa9761dd55662defe68a77d02cd50e7dd22bc4c013f62a1b7080601bd9`
- [Source distribution](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b13/repomind-2.0.0b13.tar.gz) - SHA-256 `eae981560f5777dcac85da01d509f38c11d7937db63b0326122f42aa045a6d85`
- [SHA256SUMS.txt](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b13/SHA256SUMS.txt)

Actual public downloads matched these hashes; the downloaded wheel installed and reported
`2.0.0b13`. All b12 assets remained unchanged. See the [b13 notes](releases/v2.0.0b13.md)
for the exact tested runtimes and limits, and the [installation guide](INSTALLATION.md) or
[b12 upgrade guide](UPGRADE_B13.md) for current instructions. macOS remains untested.

## Historical published b12 (2026-10-23)

RepoMind [`v2.0.0b12`](https://github.com/raazlehra/lehraz-atlas/releases/tag/v2.0.0b12) is a
public GitHub **prerelease**, not stable v2.0.0. The tag and final source commit are
`2227f963ac3b2555e02e92ae3f733ed8f19c8f89`. Exact-commit [CI run `39924500982`](https://github.com/raazlehra/lehraz-atlas/actions/runs/39924500982)
passed all five required checks. The published assets are:

- `repomind-2.0.0b12-py3-none-any.whl` (122,274 bytes) — SHA-256 `34c751e3ffb893bcc07403d4bdf2f6d1c5154ac04e4afcac92bbdfadcf43b827`
- `repomind-2.0.0b12.tar.gz` (162,885 bytes) — SHA-256 `f4f38d4f94d15f1f42ce9b8bff4c302dda940b4283f4fadfff0145c8c42ac949`
- `SHA256SUMS.txt` (192 bytes) — SHA-256 `9758cba21dd3c6a7aa4c83b7d8ffe60226ad8d12901f3829d7c81745a96d4ecc`

GitHub's release metadata records these checksums. The maintainer reports downloading the
public artifacts, independently matching their SHA-256 values, and smoke-testing the public
wheel on Windows/Python 3.12.14 in both base and Tree-sitter configurations. This does not
establish independent customer validation, macOS validation, or Python 3.14 validation.

## Historical preparation and b11 baseline

At the start of b12 preparation, the published public prerelease was
[`v2.0.0b11`](https://github.com/raazlehra/lehraz-atlas/releases/tag/v2.0.0b11), published on
2026-10-10 as a public hardening beta. It is not stable v2.0.0. This is a historical release
record; the [GitHub Releases](https://github.com/raazlehra/lehraz-atlas/releases) page is authoritative
for current publication state and public assets:

- `repomind-2.0.0b11-py3-none-any.whl` — SHA-256
  `3202f593084a5f13cbe68c21bc7a2bc3c6207671a28e10303267bf0b0594ba9f`
- `repomind-2.0.0b11.tar.gz` — SHA-256
  `8814e9ab9ca134fc7b34ae8b1f91030490411a29c39c8af5c660bb8dacb24938`

The `2.0.0b12` preparation began from verified main commit
`d3a9659d16c8f9cd23e77c753ffab739cce19ff4`. It contains the merged scope from
PRs #8, #9, and #10: Node.js built-in `.mjs` test recognition and broad existing npm test-script
recommendation, bounded multiline JavaScript static imports, `.jsonl` configuration indexing,
and optional Tree-sitter-backed source-anchored `.json`/`.jsonl` fixture references. It remains
static analysis: no recommended repository commands are executed, coverage is unknown, and
wrapper-based fixture data flow remains unsupported. These notes document the earlier candidate-preparation phase; the published b12 assets are
recorded above.

The process below is a reusable future-release procedure, not an unfinished b13 publication gate. It prepares a future candidate without publishing it. Replace placeholders with
the candidate version and a suitable baseline release; do not infer that a later release exists.

## Required CI checks

The `CI` workflow has read-only repository permission and does not receive publishing credentials.
It does not deploy, create a GitHub Release, or upload to PyPI. Its expected checks are:

- `CI / tests (3.11)`
- `CI / tests (3.12)`
- `CI / tests (3.13)`
- `CI / quality`
- `CI / windows-wheel-smoke`

RepoMind requires Python 3.11+. The historical b11 release matrix explicitly validated Python
3.11–3.13. Other Python versions are not claimed as release-tested unless listed in the release
notes. The quality job runs Ruff, mypy, wheel/sdist build and inspection, and an installed-wheel
CLI/MCP smoke test on Linux. The Windows job independently builds, inspects, and installs the
wheel into a disposable environment whose path contains spaces.

## Local candidate gates

Run from the repository root containing `pyproject.toml`:

```text
python -m pytest
python -m ruff check repomind tests tools benchmarks scripts
python -m mypy repomind
python -m build
python scripts/verify_release_artifacts.py --dist-dir dist --expected-version <candidate-version>
python scripts/installed_wheel_smoke.py --wheel dist
git diff --check
```

The canonical local Ruff command names the tracked Python project areas. CI also runs
`python -m ruff check .` in a clean checkout, where unrelated local untracked directories do not
exist. Do not add broad lint exclusions to accommodate unrelated local files.

The artifact verifier requires the full Apache-2.0 license, package modules, candidate metadata,
console entrypoint, and MCP module. It rejects generated/private archive paths and tests in the
wheel. Tests are intentionally retained in the source distribution so downstream source-build
verification can run them.

## Upgrade lifecycle gate

Download the selected baseline wheel from its GitHub Release, verify its published SHA-256, then
run the lifecycle smoke with the locally built future candidate:

```text
python scripts/release_lifecycle_smoke.py \
  --baseline-wheel <baseline-wheel> \
  --candidate-wheel <candidate-wheel> \
  --baseline-version 2.0.0b13 \
  --candidate-version 2.0.0b14 \
  --baseline-sha256 6152d1fa9761dd55662defe68a77d02cd50e7dd22bc4c013f62a1b7080601bd9
```

The lifecycle uses only disposable environments and repositories. It initializes with the
baseline, adds manual memory, exercises status/context/test-impact, upgrades to the candidate,
reopens the same index, runs doctor and the queries again, uninstalls/reinstalls, and verifies
retained repository data. A separate disposable repository verifies the documented fact that
`init --force` rebuilds the database and removes manual memory stored only there. Recommended
test commands returned by RepoMind are never executed by these smokes.

Historical b12 preparation used the authentic b11 GitHub Release wheel as its baseline after
verifying SHA-256
`3202f593084a5f13cbe68c21bc7a2bc3c6207671a28e10303267bf0b0594ba9f`.

For b11, pre-release validation exercised the b10-to-b11 lifecycle against the local b11
candidate built from the release code. The final public b11 wheel was later rebuilt from the same
release commit and independently downloaded, checksum-verified, installed, and smoke-tested. The
full lifecycle sequence was not repeated against that final downloaded wheel; do not broaden the
historical evidence beyond those two validations.

## b12 candidate validation record

On 2026-10-23, the unpublished b12 candidate was validated locally on Windows with Python
`3.12.14` from verified base commit `d3a9659d16c8f9cd23e77c753ffab739cce19ff4`:

- `python -m pytest`: 326 passed and 16 skipped in 91.73 seconds. Every skip was a
  Windows symlink-creation check blocked by `WinError 1314`; the required Linux CI test jobs
  remain responsible for executing those paths.
- Ruff over `repomind tests tools benchmarks scripts`, strict mypy over `repomind`, the
  wheel/sdist build, artifact inspection for `2.0.0b12`, and `git diff --check` passed.
- Base and `[treesitter]` installed-wheel smokes passed outside the source checkout. Both
  reported Python 3.12.14 and confirmed that recommended commands were not executed.
- The authentic b11 baseline wheel was downloaded from its GitHub Release and matched SHA-256
  `3202f593084a5f13cbe68c21bc7a2bc3c6207671a28e10303267bf0b0594ba9f` before the
  b11-to-b12 lifecycle smoke preserved schema 2, repository identity, creation metadata, manual
  memory, uninstall/reinstall behavior, and documented `init --force` semantics.
- The candidate artifacts were `repomind-2.0.0b12-py3-none-any.whl` with SHA-256
  `f5e0b1fc095f870f8d0bef5f6ca7344f68df6b82ab6279032a02607e2e5a9b2a` and
  `repomind-2.0.0b12.tar.gz` with SHA-256
  `f1a7575ee07ac9df232ceaa53cd3047c180f20b31978c56359acd4897ffe2be8`.
- The installed `[treesitter]` wheel validated pinned Plumbline PR #98 commit
  `c7adfffe55c41cdb6aeab8a1e09d233b89bc47ab`: 123 indexed files, 19 JSONL files,
  zero parse errors, the three expected redstamp fixture edges at lines 409/410/416 with
  confidences 1.0/1.0/0.9, three structurally related test-impact reports with unknown
  coverage, a negative control excluding the redstamp test, and unsupported wrapper flow
  remaining unsupported. No Plumbline npm script was executed.

These are historical candidate artifacts, not published release assets and not checksums for a
later build. Required CI passed all five jobs on both verified commits:

- final candidate commit `ce8b16001ff9e8967bd1206ee442490c7cbde695` —
  [GitHub Actions run `39850116897`](https://github.com/raazlehra/lehraz-atlas/actions/runs/39850116897);
- post-merge main commit `696e3cb5d01411950474cad410494f9420800a11` —
  [GitHub Actions run `39851299675`](https://github.com/raazlehra/lehraz-atlas/actions/runs/39851299675).

Tag creation, GitHub Release creation, asset upload, and website update were separate
owner-controlled actions during candidate preparation. The b12 prerelease has now been
published; the website update is tracked separately.

## Future publication gate

Before publishing any future candidate, require all of the following for the exact candidate
commit:

- all required GitHub CI checks green;
- source and package metadata agree on the candidate version;
- clean tracked working tree and reviewed release notes;
- local build, artifact inspection, Windows installed-wheel smoke, and suitable baseline lifecycle
  evidence;
- Linux installed-wheel evidence from the actual GitHub Actions run;
- recorded wheel and sdist SHA-256 hashes;
- no unresolved P0 blocker or release-critical security/documentation ambiguity.

Tag creation, GitHub Release creation, asset upload, and any publishing action require separate
owner authorization. A green local run alone is not permission to push or publish.

## Recommended `main` protection

After the workflow has run and GitHub has established the check names, require pull requests and
all five checks listed above, block force pushes and branch deletion, and require branches to be
up to date before merge. Decide and document whether administrators may bypass these rules;
security-sensitive release branches should normally avoid an unreviewed admin bypass.
