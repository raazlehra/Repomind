from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SKILL_BEGIN = "<!-- REPOMIND-SKILL-BEGIN -->"
SKILL_END = "<!-- REPOMIND-SKILL-END -->"
AGENTS_BEGIN = "<!-- REPOMIND-INSTRUCTIONS-BEGIN -->"
AGENTS_END = "<!-- REPOMIND-INSTRUCTIONS-END -->"

ATLAS_SKILL_BEGIN = "<!-- LEHRAZ-ATLAS-SKILL-BEGIN -->"
ATLAS_SKILL_END = "<!-- LEHRAZ-ATLAS-SKILL-END -->"
ATLAS_AGENTS_BEGIN = "<!-- LEHRAZ-ATLAS-INSTRUCTIONS-BEGIN -->"
ATLAS_AGENTS_END = "<!-- LEHRAZ-ATLAS-INSTRUCTIONS-END -->"

SKILL_CONTENT = f"""---
name: repomind
description: Use Lehraz Atlas Free's local persistent index for focused repository discovery before broad scans.
---

{SKILL_BEGIN}
# Lehraz Atlas Free (formerly RepoMind) repository discovery

Before broadly scanning a repository for a coding task, check whether Lehraz Atlas Free is initialized. If Lehraz Atlas Free MCP tools are available, prefer them over shelling out to the CLI.

If Lehraz Atlas Free is available:

1. Call `repomind_status` for the explicit repository path.
2. Call `repomind_context` with `level=1` for the user task.
3. Use selected files, symbols, and relationships for targeted discovery.
4. Read the actual source code for every file that will be modified. Source code is authoritative.
5. Query deeper details only when needed: `repomind_symbol`, `repomind_dependencies`, `repomind_callers`, `repomind_impact`, or `repomind_snippets`.
6. Do not treat Lehraz Atlas Free summaries as replacements for source inspection.
7. Do not scan the entire repository when high-confidence Lehraz Atlas Free output is sufficient.
8. Broaden inspection when Lehraz Atlas Free reports low confidence or unresolved relationships.
9. After significant changes, call `repomind_refresh` unless watch mode is active.

If MCP tools are unavailable, use the equivalent CLI fallback: `repomind status`, `repomind context "<user task>" --format markdown`, and deeper `repomind symbol/callers/dependencies/impact/snippets` commands as needed.

Lehraz Atlas Free is a navigation and context-retrieval aid. It must never prevent necessary source reads or safety checks.
{SKILL_END}
"""

AGENTS_SECTION = f"""{AGENTS_BEGIN}
## Lehraz Atlas Free

Use Lehraz Atlas Free for initial codebase discovery and task-specific context retrieval before broad repository scans. When MCP tools are available, start with `repomind_status`, then `repomind_context` at level 1, and query deeper tools only as needed. Always inspect actual source files before modifying them. If MCP is unavailable, use the equivalent `repomind status` and `repomind context "<task>"` CLI flow. Refresh Lehraz Atlas Free after significant changes when watch mode is not active.
{AGENTS_END}"""

ATLAS_SKILL_CONTENT = f"""---
name: lehraz-atlas
description: Use Lehraz Atlas Free's local persistent index for focused repository discovery, change impact, and test planning before broad scans.
---

{ATLAS_SKILL_BEGIN}
# Lehraz Atlas Free repository discovery

Before broadly scanning a repository for a coding task, check whether Lehraz Atlas Free is initialized. If `lehraz-atlas` MCP tools are available, prefer them over shelling out to the CLI.

If `lehraz-atlas` MCP is available:

1. Call `atlas_status` for the explicit repository path.
2. Call `atlas_context` with `level=1` for the user task.
3. Use selected files, symbols, and relationships for targeted discovery.
4. Read the actual source code for every file that will be modified. Source code is authoritative.
5. Query deeper details only when needed: `atlas_symbol`, `atlas_dependencies`, `atlas_callers`, `atlas_impact`, `atlas_test_impact`, or `atlas_snippets`.
6. Do not treat Lehraz Atlas Free summaries as replacements for source inspection.
7. Do not scan the entire repository when high-confidence Lehraz Atlas Free output is sufficient.
8. Broaden inspection when Lehraz Atlas Free reports low confidence or unresolved relationships.
9. After significant changes, call `atlas_refresh` unless watch mode is active (or let read tools refresh stale saved changes automatically).

If MCP tools are unavailable, use the equivalent CLI fallback: `lehraz-atlas status`, `lehraz-atlas context "<user task>" --format markdown`, `lehraz-atlas test-impact`, and deeper `lehraz-atlas symbol/callers/dependencies/impact/snippets` commands as needed (legacy `repomind` commands remain compatible).

Lehraz Atlas Free is a navigation and context-retrieval aid. It must never prevent necessary source reads or safety checks.
{ATLAS_SKILL_END}
"""

ATLAS_AGENTS_SECTION = f"""{ATLAS_AGENTS_BEGIN}
## Lehraz Atlas Free (Atlas-first)

Use Lehraz Atlas Free for initial codebase discovery, dependency/impact checks, and task-specific context retrieval before broad repository scans. When `lehraz-atlas` MCP tools are available, start with `atlas_status`, then `atlas_context` at level 1, and query `atlas_test_impact` or deeper `atlas_*` tools only as needed. Always inspect actual source files before modifying them. If MCP is unavailable, use the equivalent `lehraz-atlas status`, `lehraz-atlas context "<task>"`, and `lehraz-atlas test-impact` CLI flow (legacy `repomind` / `repomind_*` integrations remain compatible). Refresh Lehraz Atlas Free after significant changes when watch mode is not active.
{ATLAS_AGENTS_END}"""


@dataclass(frozen=True, slots=True)
class InstallResult:
    skill_path: str
    skill_action: str
    agents_path: str
    agents_action: str


def _update_managed_skill(
    skill_path: Path,
    template: str,
    begin_marker: str,
    end_marker: str,
    *,
    updated_label: str,
) -> str:
    skill_path.parent.mkdir(parents=True, exist_ok=True)
    if not skill_path.exists():
        skill_path.write_text(template, encoding="utf-8")
        return "created"
    existing_skill = skill_path.read_text(encoding="utf-8", errors="replace")
    begin = existing_skill.find(begin_marker)
    end = existing_skill.find(end_marker)
    if (
        existing_skill.count(begin_marker) == 1
        and existing_skill.count(end_marker) == 1
        and 0 <= begin < end
    ):
        managed = template.split(begin_marker, 1)[1].split(end_marker, 1)[0]
        updated = existing_skill[: begin + len(begin_marker)] + managed + existing_skill[end:]
        if existing_skill == updated:
            return "unchanged"
        skill_path.write_text(updated, encoding="utf-8")
        return updated_label
    return "preserved existing unmanaged skill"


def _append_managed_agents(
    agents_path: Path,
    section: str,
    begin_marker: str,
    end_marker: str,
) -> str:
    if not agents_path.exists():
        agents_path.write_text("# Agent instructions\n\n" + section + "\n", encoding="utf-8")
        return "created"
    existing = agents_path.read_text(encoding="utf-8", errors="replace")
    if begin_marker in existing and end_marker in existing:
        return "unchanged"
    separator = (
        ""
        if not existing or existing.endswith("\n\n")
        else ("\n" if existing.endswith("\n") else "\n\n")
    )
    agents_path.write_text(existing + separator + section + "\n", encoding="utf-8")
    return "appended"


def install_codex(root: Path, *, atlas: bool = False) -> InstallResult:
    if atlas:
        skill_path = root / ".codex" / "skills" / "lehraz-atlas" / "SKILL.md"
        skill_action = _update_managed_skill(
            skill_path,
            ATLAS_SKILL_CONTENT,
            ATLAS_SKILL_BEGIN,
            ATLAS_SKILL_END,
            updated_label="updated Lehraz Atlas-managed skill",
        )
        agents_path = root / "AGENTS.md"
        agents_action = _append_managed_agents(
            agents_path, ATLAS_AGENTS_SECTION, ATLAS_AGENTS_BEGIN, ATLAS_AGENTS_END
        )
    else:
        skill_path = root / ".codex" / "skills" / "repomind" / "SKILL.md"
        skill_action = _update_managed_skill(
            skill_path,
            SKILL_CONTENT,
            SKILL_BEGIN,
            SKILL_END,
            updated_label="updated RepoMind-managed skill",
        )
        agents_path = root / "AGENTS.md"
        agents_action = _append_managed_agents(
            agents_path, AGENTS_SECTION, AGENTS_BEGIN, AGENTS_END
        )
    return InstallResult(
        skill_path.relative_to(root).as_posix(),
        skill_action,
        agents_path.relative_to(root).as_posix(),
        agents_action,
    )
