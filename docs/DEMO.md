# Lehraz Atlas Free Public CLI Demo

This short demo shows local indexing, bounded task retrieval, and change-aware test-impact
analysis without using proprietary source or modifying the demo repository.

Use a clean, disposable clone of Lehraz Atlas Free (formerly RepoMind) or another public repository that is safe to show.
The commands below were checked against the current CLI. Install a published GitHub Release
wheel first by following [INSTALLATION.md](INSTALLATION.md); do not use plain
`pip install repomind`, which currently resolves an unrelated PyPI project.

## Setup

Use an already activated isolated environment. For the published `v2.0.0b14` wheel, download the
[published b14 wheel](https://github.com/raazlehra/lehraz-atlas/releases/download/v2.0.0b14/repomind-2.0.0b14-py3-none-any.whl),
then verify it before installation:

~~~powershell
$WheelPath = (Resolve-Path "C:\Downloads\repomind-2.0.0b14-py3-none-any.whl").Path
$Expected = "78543f62ca09604fa09e6ca833f94c40e4cbba5241ee0f2f612fbd7e775ea83e"
if ((Get-FileHash -LiteralPath $WheelPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Expected) { throw "Lehraz Atlas wheel checksum mismatch" }
python -m pip install $WheelPath
lehraz-atlas --version
~~~

Then open Windows PowerShell at the safe repository root:

```powershell
Set-Location "C:\path\to\lehraz-atlas"
```

The current demo wheel is [v2.0.0b14](https://github.com/raazlehra/lehraz-atlas/releases/tag/v2.0.0b14),
published on December 9, 2026, and must report `Lehraz Atlas Free 2.0.0b14 (formerly RepoMind)`.
Historical `b13`, `b12`, and `b11` wheels report `RepoMind 2.0.0b13`, `2.0.0b12`, and `2.0.0b11`
respectively.

## Demo flow

The commands below use `lehraz-atlas` (`2.0.0b14`+); legacy `repomind` (and historical `v2.0.0b13`) remains compatible.

### 1. Build the local index

```powershell
lehraz-atlas init
lehraz-atlas status
```

Explain that the index is stored locally under `.repomind/`. Read the actual status output;
do not quote prepared file or symbol counts.

### 2. Retrieve bounded task context

```powershell
lehraz-atlas context "tighten test-impact evidence limits" --explain
```

Point out the selected files, symbols, relationships, tests, and ranking explanations. These
are discovery evidence, not a guarantee that every relevant runtime path was found.

### 3. Analyze a hypothetical change set

```powershell
lehraz-atlas test-impact -C . --format markdown repomind/test_impact.py repomind/cli.py
```

The two repository-relative paths are explicit analysis inputs; no source edit is required.
Show the changed files, affected areas, existing tests, uncovered areas, and recommended commands
in the Markdown output. Rerun with `--format json` when the audience needs the explicit
completeness, lower-bound, and truncation fields shown in the sanitized sample report.

Explain that Lehraz Atlas Free does not run the recommended commands. A developer or trusted agent must
review the evidence, verify each command and working directory, and decide what to execute.
Confidence labels summarize static evidence; they are not probabilities or correctness claims.

With `2.0.0b13` and the optional Tree-sitter extra, a maintainer may also show
source-anchored `.json`/`.jsonl` fixture relationships. State explicitly that wrapper-based data
flow remains unsupported, coverage is unknown, and the recommended npm command is not executed.

For a compact example with verified output fields, see
[SAMPLE_TEST_IMPACT_REPORT.md](SAMPLE_TEST_IMPACT_REPORT.md).

## Presenter guardrails

- Use only public or synthetic source and keep private remotes, branches, paths, tickets, and
  environment files off screen.
- Let the terminal provide counts and paths; do not invent output or benchmark claims.
- Do not claim that static analysis proves runtime behavior, security, or exhaustive coverage.
- Respect `truncated`, `discovery_complete`, and lower-bound metadata before interpreting totals.
- Keep recommended commands visible as suggestions; do not execute them as part of this demo.

## Command-only version

See `scripts/demo_commands.txt` for the copy/paste command list.
