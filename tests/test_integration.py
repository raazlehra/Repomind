from __future__ import annotations

from pathlib import Path

import pytest

from repomind.cli import atlas_main, main
from repomind.integration import (
    AGENTS_BEGIN,
    AGENTS_END,
    ATLAS_AGENTS_BEGIN,
    ATLAS_AGENTS_END,
    ATLAS_SKILL_BEGIN,
    ATLAS_SKILL_END,
    SKILL_BEGIN,
    SKILL_END,
    install_codex,
)


def test_install_codex_creates_skill_and_agents(tmp_path: Path) -> None:
    result = install_codex(tmp_path)
    assert result.skill_action == "created"
    assert SKILL_BEGIN in (tmp_path / result.skill_path).read_text()
    assert AGENTS_BEGIN in (tmp_path / "AGENTS.md").read_text()


def test_agents_md_append_is_idempotent(tmp_path: Path) -> None:
    agents = tmp_path / "AGENTS.md"
    agents.write_text("# Existing\n\nKeep this.\n")
    first = install_codex(tmp_path)
    content = agents.read_text()
    second = install_codex(tmp_path)
    assert first.agents_action == "appended"
    assert second.agents_action == "unchanged"
    assert agents.read_text() == content
    assert content.count(AGENTS_BEGIN) == 1
    assert "Keep this." in content


def test_unmanaged_skill_is_preserved(tmp_path: Path) -> None:
    skill = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("custom skill")
    result = install_codex(tmp_path)
    assert result.skill_action == "preserved existing unmanaged skill"
    assert skill.read_text() == "custom skill"


def test_rebrand_preserves_user_content_and_legacy_marked_agents(tmp_path: Path) -> None:
    skill = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    prefix = "---\nname: repomind\n---\nUser introduction.\n"
    suffix = "\nUser-specific instructions.\n"
    skill.write_text(prefix + SKILL_BEGIN + "\nOld managed copy\n" + SKILL_END + suffix)
    agents = tmp_path / "AGENTS.md"
    old_agents = f"# Custom\n{AGENTS_BEGIN}\n## RepoMind\nLegacy instructions\n{AGENTS_END}\n"
    agents.write_text(old_agents)

    first = install_codex(tmp_path)
    second = install_codex(tmp_path)

    assert first.skill_action == "updated RepoMind-managed skill"
    assert second.skill_action == "unchanged"
    assert skill.read_text().startswith(prefix + SKILL_BEGIN)
    assert skill.read_text().endswith(SKILL_END + suffix)
    assert "Lehraz Atlas Free" in skill.read_text()
    assert skill.read_text().count(SKILL_BEGIN) == 1
    assert agents.read_text() == old_agents
    assert first.agents_action == second.agents_action == "unchanged"


def test_ambiguous_skill_markers_do_not_overwrite_user_content(tmp_path: Path) -> None:
    skill = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    content = SKILL_END + "\nCustom\n" + SKILL_BEGIN
    skill.write_text(content)
    result = install_codex(tmp_path)
    assert result.skill_action == "preserved existing unmanaged skill"
    assert skill.read_text() == content


def test_install_codex_atlas_creates_atlas_first_skill_and_agents(tmp_path: Path) -> None:
    result = install_codex(tmp_path, atlas=True)
    assert result.skill_path == ".codex/skills/lehraz-atlas/SKILL.md"
    assert result.skill_action == "created"
    assert result.agents_action == "created"
    skill_text = (tmp_path / result.skill_path).read_text(encoding="utf-8")
    agents_text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert ATLAS_SKILL_BEGIN in skill_text
    assert "primary" in skill_text.lower()
    assert "legacy fallback" in skill_text.lower()
    assert "atlas_status" in skill_text
    assert "atlas_context" in skill_text
    assert "atlas_test_impact" in skill_text
    assert "lehraz-atlas status" in skill_text
    assert ATLAS_AGENTS_BEGIN in agents_text
    assert "primary" in agents_text.lower()
    assert "fallback" in agents_text.lower()
    assert "atlas_status" in agents_text
    assert "lehraz-atlas context" in agents_text


def test_install_codex_atlas_upgrades_existing_repomind_without_conflicting_instructions(
    tmp_path: Path,
) -> None:
    legacy_skill = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    legacy_skill.parent.mkdir(parents=True)
    legacy_prefix = "---\nname: repomind\n---\nUser intro.\n"
    legacy_suffix = "\nUser legacy note.\n"
    legacy_skill.write_text(
        f"{legacy_prefix}{SKILL_BEGIN}\n1. Call `repomind_status`\n{SKILL_END}{legacy_suffix}",
        encoding="utf-8",
    )

    atlas_skill = tmp_path / ".codex" / "skills" / "lehraz-atlas" / "SKILL.md"
    atlas_skill.parent.mkdir(parents=True)
    atlas_prefix = "---\nname: lehraz-atlas\n---\nAtlas user intro.\n"
    atlas_suffix = "\nAtlas user footer.\n"
    atlas_skill.write_text(
        atlas_prefix + ATLAS_SKILL_BEGIN + "\nOld Atlas body\n" + ATLAS_SKILL_END + atlas_suffix,
        encoding="utf-8",
    )

    agents = tmp_path / "AGENTS.md"
    old_agents = (
        f"# Custom Header\n\nKeep me.\n\n{AGENTS_BEGIN}\n## RepoMind\nLegacy section\n{AGENTS_END}\n\n# Trailing\n"
    )
    agents.write_text(old_agents, encoding="utf-8")

    first = install_codex(tmp_path, atlas=True)
    second = install_codex(tmp_path, atlas=True)
    after_legacy = install_codex(tmp_path, atlas=False)

    assert first.skill_action == "updated Lehraz Atlas-managed skill"
    assert second.skill_action == "unchanged"
    assert first.agents_action == "updated legacy-marked agents to Atlas-first"
    assert second.agents_action == "unchanged"
    assert after_legacy.agents_action == "unchanged"

    demoted_legacy = legacy_skill.read_text(encoding="utf-8")
    assert demoted_legacy.startswith(legacy_prefix + SKILL_BEGIN)
    assert demoted_legacy.endswith(SKILL_END + legacy_suffix)
    assert "Legacy Fallback Only" in demoted_legacy
    assert "1. Call `repomind_status`" not in demoted_legacy

    updated_atlas = atlas_skill.read_text(encoding="utf-8")
    assert updated_atlas.startswith(atlas_prefix + ATLAS_SKILL_BEGIN)
    assert updated_atlas.endswith(ATLAS_SKILL_END + atlas_suffix)
    assert "atlas_status" in updated_atlas

    agents_text = agents.read_text(encoding="utf-8")
    assert "Keep me." in agents_text
    assert "# Trailing" in agents_text
    assert AGENTS_BEGIN in agents_text and AGENTS_END in agents_text
    assert ATLAS_AGENTS_BEGIN not in agents_text
    assert "atlas_status" in agents_text
    assert "Legacy section" not in agents_text


def test_install_codex_atlas_preserves_unmanaged_legacy_skill_and_demotes_dual_agents_blocks(
    tmp_path: Path,
) -> None:
    unmanaged_legacy = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    unmanaged_legacy.parent.mkdir(parents=True)
    unmanaged_legacy.write_text("custom unmanaged repomind skill", encoding="utf-8")

    agents = tmp_path / "AGENTS.md"
    agents.write_text(
        f"# Repo\n\n{AGENTS_BEGIN}\n## RepoMind\nCall repomind_status\n{AGENTS_END}\n\n"
        f"{ATLAS_AGENTS_BEGIN}\nOld atlas\n{ATLAS_AGENTS_END}\n",
        encoding="utf-8",
    )

    first = install_codex(tmp_path, atlas=True)
    second = install_codex(tmp_path, atlas=True)

    assert unmanaged_legacy.read_text(encoding="utf-8") == "custom unmanaged repomind skill"
    assert first.agents_action == "updated Lehraz Atlas-managed agents"
    assert second.agents_action == "unchanged"
    agents_text = agents.read_text(encoding="utf-8")
    assert "Legacy Fallback Only" in agents_text
    assert "Call repomind_status" not in agents_text
    assert "atlas_status" in agents_text
    assert agents_text.count(ATLAS_AGENTS_BEGIN) == 1
    assert agents_text.count(AGENTS_BEGIN) == 1


@pytest.mark.parametrize(
    "malformed_content",
    [
        f"# Header\n{AGENTS_BEGIN}\nMissing close\n",
        f"# Header\nMissing open\n{AGENTS_END}\n",
        f"# Header\n{AGENTS_BEGIN}\nOne\n{AGENTS_END}\n{AGENTS_BEGIN}\nTwo\n{AGENTS_END}\n",
        f"# Header\n{AGENTS_END}\nReversed\n{AGENTS_BEGIN}\n",
        f"# Header\n{ATLAS_AGENTS_BEGIN}\nMissing atlas close\n",
        f"# Header\nMissing atlas open\n{ATLAS_AGENTS_END}\n",
        f"# Header\n{ATLAS_AGENTS_BEGIN}\nA\n{ATLAS_AGENTS_END}\n{ATLAS_AGENTS_BEGIN}\nB\n{ATLAS_AGENTS_END}\n",
        f"# Header\n{ATLAS_AGENTS_END}\nReversed atlas\n{ATLAS_AGENTS_BEGIN}\n",
    ],
)
@pytest.mark.parametrize("atlas", [False, True])
def test_agents_md_malformed_markers_do_not_append_or_overwrite(
    tmp_path: Path, malformed_content: str, atlas: bool
) -> None:
    agents = tmp_path / "AGENTS.md"
    agents.write_text(malformed_content, encoding="utf-8")
    result = install_codex(tmp_path, atlas=atlas)
    assert result.agents_action == "preserved existing agents with malformed markers"
    assert agents.read_text(encoding="utf-8") == malformed_content


@pytest.mark.parametrize(
    "ambiguous_content",
    [
        (
            "# User Header\r\n"
            f"{AGENTS_BEGIN}\r\nlegacy outer\r\n"
            f"{ATLAS_AGENTS_BEGIN}\r\natlas inner\r\n{ATLAS_AGENTS_END}\r\n"
            f"{AGENTS_END}\r\n# User Footer\r\n"
        ),
        (
            "# User Header\r\n"
            f"{ATLAS_AGENTS_BEGIN}\r\natlas outer\r\n"
            f"{AGENTS_BEGIN}\r\nlegacy inner\r\n{AGENTS_END}\r\n"
            f"{ATLAS_AGENTS_END}\r\n# User Footer\r\n"
        ),
        (
            "# User Header\r\n"
            f"{AGENTS_BEGIN}\r\nlegacy start\r\n"
            f"{ATLAS_AGENTS_BEGIN}\r\noverlap\r\n"
            f"{AGENTS_END}\r\nmore atlas\r\n"
            f"{ATLAS_AGENTS_END}\r\n# User Footer\r\n"
        ),
        (
            "# User Header\r\n"
            f"{ATLAS_AGENTS_BEGIN}\r\natlas start\r\n"
            f"{AGENTS_BEGIN}\r\noverlap\r\n"
            f"{ATLAS_AGENTS_END}\r\nmore legacy\r\n"
            f"{AGENTS_END}\r\n# User Footer\r\n"
        ),
    ],
    ids=[
        "atlas-nested-in-legacy",
        "legacy-nested-in-atlas",
        "interleaved-legacy-then-atlas",
        "interleaved-atlas-then-legacy",
    ],
)
@pytest.mark.parametrize("atlas", [False, True])
def test_agents_md_nested_or_interleaved_markers_preserve_bytes(
    tmp_path: Path, ambiguous_content: str, atlas: bool
) -> None:
    agents = tmp_path / "AGENTS.md"
    original_bytes = ambiguous_content.encode("utf-8")
    agents.write_bytes(original_bytes)
    result = install_codex(tmp_path, atlas=atlas)
    assert result.agents_action == "preserved existing agents with malformed markers"
    assert agents.read_bytes() == original_bytes


@pytest.mark.parametrize("order", ["legacy_then_atlas", "atlas_then_legacy"])
def test_agents_md_valid_disjoint_blocks_both_orders(tmp_path: Path, order: str) -> None:
    agents = tmp_path / "AGENTS.md"
    legacy_block = f"{AGENTS_BEGIN}\nold legacy\n{AGENTS_END}"
    atlas_block = f"{ATLAS_AGENTS_BEGIN}\nold atlas\n{ATLAS_AGENTS_END}"
    if order == "legacy_then_atlas":
        first_block, second_block = legacy_block, atlas_block
    else:
        first_block, second_block = atlas_block, legacy_block

    agents.write_text(
        f"# Header\n\n{first_block}\n\n# Between Blocks\n\n{second_block}\n\n# Footer\n",
        encoding="utf-8",
    )

    first = install_codex(tmp_path, atlas=True)
    second = install_codex(tmp_path, atlas=True)

    assert first.agents_action == "updated Lehraz Atlas-managed agents"
    assert second.agents_action == "unchanged"

    updated = agents.read_text(encoding="utf-8")
    assert "# Header" in updated
    assert "# Between Blocks" in updated
    assert "# Footer" in updated
    assert "Legacy Fallback Only" in updated
    assert "atlas_status" in updated
    assert updated.index("# Header") < updated.index("# Between Blocks") < updated.index("# Footer")


def test_install_codex_atlas_ambiguous_markers_do_not_overwrite(tmp_path: Path) -> None:
    skill = tmp_path / ".codex" / "skills" / "lehraz-atlas" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    content = ATLAS_SKILL_END + "\nCustom\n" + ATLAS_SKILL_BEGIN
    skill.write_text(content, encoding="utf-8")
    result = install_codex(tmp_path, atlas=True)
    assert result.skill_action == "preserved existing unmanaged skill"
    assert skill.read_text(encoding="utf-8") == content


def test_cli_atlas_install_codex_uses_atlas_first_mode(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    import json

    assert atlas_main(["install-codex", str(tmp_path), "--format", "json"]) == 0
    atlas_out = json.loads(capsys.readouterr().out)
    assert atlas_out["skill"]["path"] == ".codex/skills/lehraz-atlas/SKILL.md"
    assert atlas_out["next_step"] == 'Run: lehraz-atlas context "<task>" --format markdown'

    assert main(["install-codex", str(tmp_path), "--format", "json"]) == 0
    legacy_out = json.loads(capsys.readouterr().out)
    assert legacy_out["skill"]["path"] == ".codex/skills/repomind/SKILL.md"
    assert legacy_out["next_step"] == 'Run: repomind context "<task>" --format markdown'
