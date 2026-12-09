# Lehraz Atlas Free MCP Integration

Lehraz Atlas Free MCP exposes the existing local Lehraz Atlas Free index and retrieval APIs to coding agents through the standard Model Context Protocol. It is a thin adapter over Lehraz Atlas Free's Python APIs; it does not shell out to the CLI and does not replace the retrieval engine.

## Transport

Lehraz Atlas Free uses the standard local MCP stdio transport. The client launches `lehraz-atlas mcp` (or legacy `repomind mcp`) as a child process and communicates over stdin/stdout. Lehraz Atlas Free does not define a custom protocol.

## Server command

The `2.0.0b14` compatibility surface supports two interfaces over the same analysis and storage implementation:

| Launch | Server identity | Tool namespace |
| --- | --- | --- |
| `lehraz-atlas mcp` | `lehraz-atlas` | Exactly 12 `atlas_*` tools |
| `repomind mcp` | `repomind` | Exactly 12 legacy `repomind_*` tools |
| `python -m repomind mcp` | `repomind` | Exactly 12 legacy `repomind_*` tools |

Each server exposes only its selected namespace. The shared suffixes are `status`, `context`, `symbol`, `callers`, `dependencies`, `impact`, `test_impact`, `snippets`, `refresh`, `map`, `stats`, and `memory`. Arguments, input/output schemas, strict validation, error payloads, and `.repomind` data remain compatible.

> **Version note (`v2.0.0b14` vs. `v2.0.0b13`):** `v2.0.0b14` introduces `lehraz-atlas` and `12` `atlas_*` tool IDs while preserving legacy `repomind` (`12` `repomind_*` tools). The historical `v2.0.0b13` wheel supports only `repomind` / `repomind_*`.

Existing registrations are never automatically edited. To opt into Atlas in a `2.0.0b14`+ environment, select the absolute `lehraz-atlas` executable from that environment and pass `mcp`:

```powershell
& "C:\path\to\lehraz-atlas-venv\Scripts\lehraz-atlas.exe" mcp
```

For `v2.0.0b13` or legacy `repomind_*` compatibility, configure clients with the absolute Python interpreter from that environment:

```powershell
& "C:\path\to\repomind-venv\Scripts\python.exe" -m repomind mcp
```

Using an explicit environment path avoids picking up a stale shim elsewhere on `PATH`. The server reserves stdout for JSON-RPC protocol messages; diagnostics belong on stderr.

## Codex CLI, IDE extension, and managed instructions — verified

The installed Codex CLI's current syntax for registering `lehraz-atlas` as a stdio server is:

```powershell
$atlasExe = (Resolve-Path "C:\path\to\lehraz-atlas-venv\Scripts\lehraz-atlas.exe").Path
codex mcp list
codex mcp get lehraz-atlas  # run only if the name is already listed
codex mcp add lehraz-atlas -- $atlasExe mcp
codex mcp list
codex mcp get lehraz-atlas
```

To retain an existing legacy `repomind` registration side-by-side (`repomind` or `repomind-dev`), keep its server name separate rather than overwriting it. Codex stores MCP configuration in `~/.codex/config.toml`; the Codex CLI, Codex IDE extension, and ChatGPT desktop app share it on the same Codex host. Restart or reload the active session if a newly added server is not yet in that session's tool catalog.

### Repository Codex skill and `AGENTS.md`

To install Atlas-first repository instructions without touching existing unmanaged content or legacy `REPOMIND-*` markers:

```powershell
lehraz-atlas install-codex .
```

- Writes `.codex/skills/lehraz-atlas/SKILL.md` delimited by `<!-- LEHRAZ-ATLAS-SKILL-BEGIN -->` and `<!-- LEHRAZ-ATLAS-SKILL-END -->` establishing `lehraz-atlas` / `atlas_*` as primary (`repomind` as legacy fallback only).
- If a managed `.codex/skills/repomind/SKILL.md` exists, demotes its managed section in-place to legacy-fallback-only to avoid conflicting active instructions while preserving unmanaged content.
- Upgrades an existing valid `<!-- REPOMIND-INSTRUCTIONS-* -->` block in `AGENTS.md` in-place to Atlas-first, or appends `<!-- LEHRAZ-ATLAS-INSTRUCTIONS-BEGIN/END -->` when absent; if existing managed markers are missing an opening/closing tag, duplicated, or reversed, leaves `AGENTS.md` untouched without appending a duplicate block.

Use `repomind install-codex .` when targeting legacy `repomind_*` registrations.

This MCP transport, tool discovery, status call, and functional retrieval were exercised through Codex during Days 6 and 7, and rechecked against Codex CLI `0.141.0` on Day 8; `lehraz-atlas` (`2.0.0b14`) stdio registration (`12` `atlas_*` tools) and side-by-side `repomind` preservation were verified in `0.165.0`. See the [official Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp.md) for current client configuration behavior.

## Antigravity — verified global MCP config

Antigravity reads global MCP server definitions from `~/.gemini/config/mcp_config.json` (Windows: `%USERPROFILE%\.gemini\config\mcp_config.json`). Add `"lehraz-atlas"` under `"mcpServers"` without removing existing entries:

```json
{
  "mcpServers": {
    "lehraz-atlas": {
      "command": "C:\\path\\to\\lehraz-atlas-venv\\Scripts\\lehraz-atlas.exe",
      "args": [
        "mcp"
      ]
    }
  }
}
```

- **Workspace & global rules/skills**: Antigravity discovers workspace rules/skills in `AGENTS.md`, `GEMINI.md`, and `.agents/skills/*/SKILL.md`, and global customizations in `~/.gemini/config/`. Prefer `atlas_status` and `atlas_context` (`level=1`) when `lehraz-atlas` is registered, and keep existing legacy `repomind` configurations intact if older clients depend on them.
- Restart or start a new Antigravity session after editing `~/.gemini/config/mcp_config.json` so the tool catalog refreshes.

## GitHub Copilot CLI — configuration guidance; functional validation pending

Current GitHub documentation defines the stdio form below:

```powershell
$atlasExe = (Resolve-Path "C:\path\to\lehraz-atlas-venv\Scripts\lehraz-atlas.exe").Path
copilot mcp add lehraz-atlas -- $atlasExe mcp
copilot mcp list --json
copilot mcp get lehraz-atlas --json
```

`copilot mcp add` writes user configuration under `~/.copilot/mcp-config.json`. Copilot CLI also loads project configuration from repository-root `.mcp.json` or `.github/mcp.json` after folder trust is granted. A project-local example is:

```json
{
  "mcpServers": {
    "lehraz-atlas": {
      "type": "local",
      "command": "C:\\path\\to\\lehraz-atlas-venv\\Scripts\\lehraz-atlas.exe",
      "args": ["mcp"],
      "tools": ["*"]
    }
  }
}
```

Review project MCP files before trusting a repository. Copilot CLI can require approval for MCP tool calls. Its configuration is distinct from VS Code's `.vscode/mcp.json`; Copilot CLI does not read that VS Code-specific `servers` shape directly. See GitHub's [Copilot CLI MCP instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers).

The underlying MCP protocol was validated with Codex and direct MCP clients, but Copilot CLI was not installed in the Day 6 or Day 8 environment; a Copilot functional transcript remains pending.

## VS Code Copilot Chat — verified (`2.0.0b10` legacy protocol)

For a workspace-specific VS Code configuration, create `.vscode/mcp.json`:

```json
{
  "servers": {
    "lehraz-atlas": {
      "type": "stdio",
      "command": "${workspaceFolder}\\.venv\\Scripts\\lehraz-atlas.exe",
      "args": ["mcp"]
    }
  }
}
```

This example assumes Lehraz Atlas Free (`2.0.0b14`+) is installed in the workspace's `.venv`. For `v2.0.0b13`, use `"command": "${workspaceFolder}\\.venv\\Scripts\\python.exe"` with `"args": ["-m", "repomind", "mcp"]`. VS Code's file uses the `servers` top-level key; portable/Copilot CLI project files use `mcpServers`. Workspace MCP servers are blocked in Restricted Mode, and local MCP processes can execute code with the user's access, so review the file before granting Workspace Trust or tool approval. Use **MCP: List Servers** to start, inspect, or troubleshoot the server. See the [official VS Code MCP guide](https://code.visualstudio.com/docs/agent-customization/mcp-servers).

The configuration shape matches current guidance. RepoMind `2.0.0b10` was functionally validated through VS Code Copilot Chat/Agent mode on Windows on 2026-09-25 using a workspace `.vscode/mcp.json` stdio server (connection `Running`, all 12 legacy tools discovered, `repomind_status`, `repomind_context`, and `repomind_test_impact` exercised).

## Claude Code — documented only

Claude Code was available locally and its installed help matched the current official stdio form, but it was not registered or functionally queried during Day 8:

```powershell
$atlasExe = (Resolve-Path "C:\path\to\lehraz-atlas-venv\Scripts\lehraz-atlas.exe").Path
claude mcp add --transport stdio --scope local lehraz-atlas -- $atlasExe mcp
claude mcp list
claude mcp get lehraz-atlas
```

Use `--scope project` only when a shared project configuration is intended and reviewed. Project servers require workspace trust/approval. See Anthropic's [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp). This section is setup guidance, not a claim of completed Lehraz Atlas Free+Claude compatibility testing.

## Tools

Each tool below exists in `lehraz-atlas` (`atlas_*`) and in legacy `repomind` (`repomind_*`) with identical input/output schemas:

`atlas_status` (legacy: `repomind_status`)

Checks whether an explicit repository path has a Lehraz Atlas Free index. Returns repository path, initialization state, health, indexed file count, changed/new/deleted/renamed counts where available, Git branch/HEAD where available, and whether refresh is recommended.

`atlas_context` (legacy: `repomind_context`)

Returns task-aware structured context using the existing retriever. Inputs are `repository`, `task`, optional `budget`, optional `level` defaulting to `1`, and optional `explain` defaulting to `false`. The response includes architecture, relevant evidence-backed memory, deterministic intent labels, ranked files, grouped primary/related/test files, routes, symbols, relationships, likely change surface, budget state, provider-neutral metrics, retrieval confidence, and a structured freshness payload. With `explain: true`, ranked files include human-readable explanations and score components. It does not return whole source files.

`atlas_stats` (legacy: `repomind_stats`)

Returns repository intelligence metrics from the current index: indexed files, symbols, routes, relationships, repository memory counts, repository text bytes represented, estimated repository tokens, token-estimation method, last refresh, and freshness reuse counts.

`atlas_memory` (legacy: `repomind_memory`)

Returns bounded repository memory. With `task`, it returns memory records relevant to that task. Without `task`, it lists memory records with optional `category`, `status`, and `limit` filters. Responses include facts, category, status, source type, evidence paths, optional symbols, and evidence hashes. This tool is intentionally bounded and does not expose the whole memory database by default.

`atlas_symbol` (legacy: `repomind_symbol`)

Looks up matching symbols and returns candidates with file, line range, signature, symbol type, and useful relationships. Ambiguous matches are returned as candidates rather than silently choosing one.

`atlas_callers` (legacy: `repomind_callers`)

Returns resolvable incoming call relationships for a symbol while preserving Lehraz Atlas Free confidence labels.

`atlas_dependencies` (legacy: `repomind_dependencies`)

Returns outgoing structural dependencies for an indexed file or symbol target.

`atlas_impact` (legacy: `repomind_impact`)

Returns direct dependents, possible indirect dependents, affected tests, affected routes, UI components where known, and confidence/relationship types. Heuristic impact is labelled as heuristic.

`atlas_test_impact` (legacy: `repomind_test_impact`)

Builds a bounded change-aware analysis from working-tree changes, a Git `base`, or explicit `changed_files`. It returns repository-relative evidence, deterministic recommended command strings, argument arrays, working directories, budgets, and truncation metadata. Vitest, Jest, Playwright, Python, Gradle, and other test families remain separate recommendations owned by their nearest project manifest.

Change-selection truncation metadata reports retained and processed counts, whether discovery completed, whether `total_discovered` is only a lower bound, truncation reasons, and bounded Git stdout/stderr diagnostics. `total_discovered_is_lower_bound` is false when an exact supplied-sequence total is known, even if only `max_changed_files` entries were processed.

Evidence metadata distinguishes bounded retention from bounded discovery. Reaching `max_evidence_candidates` can truncate retained evidence while discovery remains complete; reaching `max_evidence_candidates_scanned` makes the discovered count a lower bound. Explicit changed-file paths reject NUL bytes, invalid UTF-8 scalar data, drive-relative paths, traversal, and absolute paths outside the repository.

The tool is strictly analysis-only: its schema has no execution option and Lehraz Atlas Free never runs recommended commands or repository test code. Codex, Antigravity, CI, or a developer must separately review, approve, and execute a recommendation in an appropriately trusted environment.

`atlas_snippets` (legacy: `repomind_snippets`)

Returns bounded source snippets for an indexed symbol or file target. Use `line_bound` and `token_bound` to keep snippets compact. This tool is not a generic filesystem reader.

`atlas_refresh` (legacy: `repomind_refresh`)

Runs incremental refresh for changed files and returns new, modified, deleted, renamed, parsed file count, elapsed time, and index health. It does not perform a full rebuild unless the existing Lehraz Atlas Free refresh path requires it.

`atlas_map` (legacy: `repomind_map`)

Returns the compact repository map with optional depth and symbols.

## Progressive Workflow

1. Call `atlas_status` for the explicit repository (legacy: `repomind_status`).
2. Call `atlas_context` with `level=1` for the task (legacy: `repomind_context`).
3. Inspect actual source files in the coding environment before changing code.
4. Query `atlas_symbol`, `atlas_dependencies`, `atlas_callers`, or `atlas_impact` only when deeper structural detail is needed.
5. Use `atlas_test_impact` before choosing tests for changed or explicitly selected files; review its evidence and commands rather than executing recommendations blindly.
6. Query `atlas_memory` when the agent needs durable repository facts without a full context pack.
7. Use `atlas_snippets` for bounded snippets when helpful.
8. After significant edits, call `atlas_context` or another read tool normally; read tools refresh stale saved changes before reading the index. Use `atlas_refresh` when you want an explicit refresh result.

Start with level 1 context. Use level 3 only when the task genuinely needs deeper imports, relationships, and snippets.

## Automatic Freshness

MCP read tools check saved working-tree freshness before reading the index:

```text
save source -> MCP retrieval request -> freshness check -> incremental refresh if required -> current context
```

This does not require a Git commit, manual `atlas_refresh`, watch mode, or an MCP server restart. Watch mode remains optional and proactive; it is not the mechanism that guarantees retrieval-time freshness.

Freshness payloads use `status` to distinguish `already_fresh`, `refreshed`, and `partial`. A `partial` status means Lehraz Atlas Free has current file hashes but at least one indexed file currently has a parser error, so symbols/routes/imports from that file may be absent until the source is fixed. Unaffected files remain retrievable.

Repository Memory is freshness-aware. Automatic facts store evidence hashes derived from indexed file hashes. If evidence changes, facts move to `needs_validation`; if evidence disappears, facts move to `stale`. Manual facts remain local and explicitly marked `manual`.

## Security Model

Lehraz Atlas Free MCP remains local-first at the Lehraz Atlas Free process boundary:

- no network requests by Lehraz Atlas Free tools during normal analysis
- no telemetry, cloud upload, or external AI API path in Lehraz Atlas Free itself
- no repository source execution by test-impact; commands and argument arrays are returned as data only
- no `eval` or `exec`
- no shell execution for query tools
- no automatic storage of secret file contents or secret-like evidence paths

Every tool operates on an explicit repository path. Source snippets are served only for indexed symbols or indexed file paths under that repository. The MCP adapter should not be treated as a generic filesystem server.

Repository contents are untrusted. Lehraz Atlas Free performs static analysis and returns metadata, relationships, bounded snippets, and evidence-backed memory records. Memory records store paths and symbols as evidence, not large source payloads.

The MCP client or coding agent is a separate trust boundary. It may send metadata, command data, or snippets requested from Lehraz Atlas Free to its configured provider. Lehraz Atlas Free cannot control that client-side behavior; review the client's configuration and provider privacy terms.

## Error Behavior

Normal errors are returned as structured payloads:

```json
{
  "error": "repository_not_indexed",
  "message": "Run repomind init for this repository."
}
```

Other common errors include `invalid_arguments` and `repomind_error`. Raw internal stack traces are not exposed unless the server is started with debug behavior.

## Troubleshooting

- If a repository is not indexed, run `lehraz-atlas init <path>` (or `repomind init <path>` on `v2.0.0b13`).
- If `atlas_status` reports refresh recommended, the next read tool will refresh stale saved changes automatically. Run `atlas_refresh` or `lehraz-atlas refresh -C <path>` when you want to refresh immediately or inspect the refresh result.
- If context confidence is low, inspect source normally and broaden discovery.
- If snippets are empty, confirm the symbol or file path exists in the Lehraz Atlas Free index.
- If memory is stale or needs validation, run `lehraz-atlas memory validate -C <path>` and inspect the evidence paths before relying on the fact.

## Limitations

- Lehraz Atlas Free MCP exposes static-analysis data from the local index; it is not semantic/vector retrieval.
- Static call resolution is conservative and may miss dynamic dispatch, reflection, framework magic, and dependency injection.
- JS/TS extraction is deterministic structural extraction, with optional Tree-sitter support for declaration spans.
- Approximate tokens and context reduction percentages are local estimates, not provider billing-token counts or guaranteed credit savings.
- Repository Memory is deterministic and evidence-backed; it is not generic AI memory, semantic embeddings, or generated architecture prose.
- Lehraz Atlas Free evidence is not a security certification, and test-impact recommendations are evidence-based suggestions rather than guaranteed exhaustive coverage.
- Treat truncation and lower-bound metadata as part of the result; a bounded result must not be presented as a complete repository census.
- Confidence labels are retrieval/static-analysis signals, not calibrated probabilities.
