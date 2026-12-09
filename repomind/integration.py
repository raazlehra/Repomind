from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MarkerState = Literal["absent", "valid", "malformed"]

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

ATLAS_SKILL_BODY = """
# Lehraz Atlas Free repository discovery (Atlas-first)

`lehraz-atlas` and its `atlas_*` MCP tools are the **primary** interface for this repository. Legacy `repomind` / `repomind_*` interfaces remain available **only as a legacy fallback** when `lehraz-atlas` is unavailable.

Before broadly scanning a repository for a coding task, check whether Lehraz Atlas Free is initialized. If `lehraz-atlas` MCP tools are available, prefer them over shelling out to the CLI:

1. Call `atlas_status` for the explicit repository path.
2. Call `atlas_context` with `level=1` for the user task.
3. Use selected files, symbols, and relationships for targeted discovery.
4. Read the actual source code for every file that will be modified. Source code is authoritative.
5. Query deeper details only when needed: `atlas_symbol`, `atlas_dependencies`, `atlas_callers`, `atlas_impact`, `atlas_test_impact`, or `atlas_snippets`.
6. Do not treat Lehraz Atlas Free summaries as replacements for source inspection.
7. Do not scan the entire repository when high-confidence Lehraz Atlas Free output is sufficient.
8. Broaden inspection when Lehraz Atlas Free reports low confidence or unresolved relationships.
9. After significant changes, call `atlas_refresh` unless watch mode is active (or let read tools refresh stale saved changes automatically).

If MCP tools are unavailable, use the primary CLI flow: `lehraz-atlas status`, `lehraz-atlas context "<user task>" --format markdown`, `lehraz-atlas test-impact`, and `lehraz-atlas symbol/callers/dependencies/impact/snippets`. Use `repomind` / `repomind_*` only as a legacy fallback when `lehraz-atlas` is not installed.

Lehraz Atlas Free is a navigation and context-retrieval aid. It must never prevent necessary source reads or safety checks.
"""

ATLAS_SKILL_CONTENT = f"""---
name: lehraz-atlas
description: Primary Lehraz Atlas Free repository discovery, change impact, and test planning using lehraz-atlas and atlas_* MCP tools.
---

{ATLAS_SKILL_BEGIN}{ATLAS_SKILL_BODY}{ATLAS_SKILL_END}
"""

ATLAS_AGENTS_BODY = """
## Lehraz Atlas Free (Primary)

Use `lehraz-atlas` and its `atlas_*` MCP tools as the **primary** interface for codebase discovery, dependency/impact analysis, and test-impact planning before broad repository scans. When `lehraz-atlas` MCP is available, start with `atlas_status`, then `atlas_context` at level 1, and query `atlas_test_impact` or deeper `atlas_*` tools only as needed. Always inspect actual source files before modifying them. If MCP is unavailable, use the `lehraz-atlas status`, `lehraz-atlas context "<task>"`, and `lehraz-atlas test-impact` CLI flow. Legacy `repomind` and `repomind_*` tools are kept only as a fallback when `lehraz-atlas` is unavailable. Refresh after significant changes when watch mode is not active.
"""

ATLAS_AGENTS_SECTION = f"{ATLAS_AGENTS_BEGIN}{ATLAS_AGENTS_BODY}{ATLAS_AGENTS_END}"

LEGACY_FALLBACK_SKILL_BODY = """
# RepoMind (Legacy Fallback Only)

`lehraz-atlas` (`.codex/skills/lehraz-atlas/SKILL.md`, `atlas_*` MCP tools, and `lehraz-atlas` CLI) is the **primary** integration for this repository. Do not treat this file as a second primary workflow.

Use `repomind_*` MCP tools or `repomind` / `python -m repomind` CLI **only as a legacy fallback** when `lehraz-atlas` is unavailable (for example, on `v2.0.0b13` or older client registrations). Always inspect actual source files before editing.
"""

LEGACY_FALLBACK_SKILL_CONTENT = f"""---
name: repomind
description: Legacy fallback notice for Lehraz Atlas Free (use lehraz-atlas as primary).
---

{SKILL_BEGIN}{LEGACY_FALLBACK_SKILL_BODY}{SKILL_END}
"""

LEGACY_FALLBACK_AGENTS_BODY = """
## RepoMind (Legacy Fallback Only)

`lehraz-atlas` and `atlas_*` above are primary. Use legacy `repomind` / `repomind_*` tools only as a fallback when `lehraz-atlas` is unavailable.
"""


@dataclass(frozen=True, slots=True)
class InstallResult:
    skill_path: str
    skill_action: str
    agents_path: str
    agents_action: str


def _inspect_markers(text: str, begin_marker: str, end_marker: str) -> MarkerState:
    begin_count = text.count(begin_marker)
    end_count = text.count(end_marker)
    if begin_count == 0 and end_count == 0:
        return "absent"
    if begin_count == 1 and end_count == 1:
        begin = text.find(begin_marker)
        end = text.find(end_marker)
        if 0 <= begin < end:
            return "valid"
    return "malformed"


def _replace_managed_block(text: str, begin_marker: str, end_marker: str, body: str) -> str:
    begin = text.find(begin_marker)
    end = text.find(end_marker)
    return text[: begin + len(begin_marker)] + body + text[end:]


def _marker_ranges_disjoint(
    text: str,
    first_begin: str,
    first_end: str,
    second_begin: str,
    second_end: str,
) -> bool:
    first_start = text.find(first_begin)
    first_finish = text.find(first_end) + len(first_end)
    second_start = text.find(second_begin)
    second_finish = text.find(second_end) + len(second_end)
    return first_finish <= second_start or second_finish <= first_start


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
    if _inspect_markers(existing_skill, begin_marker, end_marker) == "valid":
        managed = template.split(begin_marker, 1)[1].split(end_marker, 1)[0]
        updated = _replace_managed_block(existing_skill, begin_marker, end_marker, managed)
        if existing_skill == updated:
            return "unchanged"
        skill_path.write_text(updated, encoding="utf-8")
        return updated_label
    return "preserved existing unmanaged skill"


def _demote_legacy_skill(root: Path) -> None:
    legacy_path = root / ".codex" / "skills" / "repomind" / "SKILL.md"
    if not legacy_path.exists():
        return
    existing = legacy_path.read_text(encoding="utf-8", errors="replace")
    if _inspect_markers(existing, SKILL_BEGIN, SKILL_END) != "valid":
        return
    updated = _replace_managed_block(existing, SKILL_BEGIN, SKILL_END, LEGACY_FALLBACK_SKILL_BODY)
    if updated != existing:
        legacy_path.write_text(updated, encoding="utf-8")


def _update_managed_agents(agents_path: Path, *, atlas: bool) -> str:
    if not agents_path.exists():
        section = ATLAS_AGENTS_SECTION if atlas else AGENTS_SECTION
        agents_path.write_text("# Agent instructions\n\n" + section + "\n", encoding="utf-8")
        return "created"

    existing = agents_path.read_text(encoding="utf-8", errors="replace")
    atlas_state = _inspect_markers(existing, ATLAS_AGENTS_BEGIN, ATLAS_AGENTS_END)
    legacy_state = _inspect_markers(existing, AGENTS_BEGIN, AGENTS_END)

    if atlas_state == "malformed" or legacy_state == "malformed":
        return "preserved existing agents with malformed markers"

    if (
        atlas_state == "valid"
        and legacy_state == "valid"
        and not _marker_ranges_disjoint(
            existing,
            ATLAS_AGENTS_BEGIN,
            ATLAS_AGENTS_END,
            AGENTS_BEGIN,
            AGENTS_END,
        )
    ):
        return "preserved existing agents with malformed markers"

    if atlas:
        if atlas_state == "valid" and legacy_state == "absent":
            updated = _replace_managed_block(
                existing, ATLAS_AGENTS_BEGIN, ATLAS_AGENTS_END, ATLAS_AGENTS_BODY
            )
            if updated == existing:
                return "unchanged"
            agents_path.write_text(updated, encoding="utf-8")
            return "updated Lehraz Atlas-managed agents"
        if atlas_state == "absent" and legacy_state == "valid":
            updated = _replace_managed_block(existing, AGENTS_BEGIN, AGENTS_END, ATLAS_AGENTS_BODY)
            if updated == existing:
                return "unchanged"
            agents_path.write_text(updated, encoding="utf-8")
            return "updated legacy-marked agents to Atlas-first"
        if atlas_state == "valid" and legacy_state == "valid":
            updated = _replace_managed_block(
                existing, ATLAS_AGENTS_BEGIN, ATLAS_AGENTS_END, ATLAS_AGENTS_BODY
            )
            updated = _replace_managed_block(
                updated, AGENTS_BEGIN, AGENTS_END, LEGACY_FALLBACK_AGENTS_BODY
            )
            if updated == existing:
                return "unchanged"
            agents_path.write_text(updated, encoding="utf-8")
            return "updated Lehraz Atlas-managed agents"
        separator = (
            ""
            if not existing or existing.endswith("\n\n")
            else ("\n" if existing.endswith("\n") else "\n\n")
        )
        agents_path.write_text(existing + separator + ATLAS_AGENTS_SECTION + "\n", encoding="utf-8")
        return "appended"

    if legacy_state == "valid" or atlas_state == "valid":
        return "unchanged"
    separator = (
        ""
        if not existing or existing.endswith("\n\n")
        else ("\n" if existing.endswith("\n") else "\n\n")
    )
    agents_path.write_text(existing + separator + AGENTS_SECTION + "\n", encoding="utf-8")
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
        _demote_legacy_skill(root)
    else:
        skill_path = root / ".codex" / "skills" / "repomind" / "SKILL.md"
        atlas_exists = (root / ".codex" / "skills" / "lehraz-atlas" / "SKILL.md").exists()
        template = LEGACY_FALLBACK_SKILL_CONTENT if atlas_exists else SKILL_CONTENT
        skill_action = _update_managed_skill(
            skill_path,
            template,
            SKILL_BEGIN,
            SKILL_END,
            updated_label="updated RepoMind-managed skill",
        )
    agents_path = root / "AGENTS.md"
    agents_action = _update_managed_agents(agents_path, atlas=atlas)
    return InstallResult(
        skill_path.relative_to(root).as_posix(),
        skill_action,
        agents_path.relative_to(root).as_posix(),
        agents_action,
    )
