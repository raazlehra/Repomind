from __future__ import annotations

from pathlib import Path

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
    assert "atlas_status" in skill_text
    assert "atlas_context" in skill_text
    assert "atlas_test_impact" in skill_text
    assert "lehraz-atlas status" in skill_text
    assert ATLAS_AGENTS_BEGIN in agents_text
    assert "atlas_status" in agents_text
    assert "lehraz-atlas context" in agents_text


def test_install_codex_atlas_preserves_legacy_skill_markers_and_unmanaged_content(
    tmp_path: Path,
) -> None:
    legacy_skill = tmp_path / ".codex" / "skills" / "repomind" / "SKILL.md"
    legacy_skill.parent.mkdir(parents=True)
    legacy_skill_text = f"{SKILL_BEGIN}\nLegacy skill\n{SKILL_END}\n"
    legacy_skill.write_text(legacy_skill_text, encoding="utf-8")

    atlas_skill = tmp_path / ".codex" / "skills" / "lehraz-atlas" / "SKILL.md"
    atlas_skill.parent.mkdir(parents=True)
    prefix = "---\nname: lehraz-atlas\n---\nUser intro.\n"
    suffix = "\nUser footer.\n"
    atlas_skill.write_text(
        prefix + ATLAS_SKILL_BEGIN + "\nOld Atlas body\n" + ATLAS_SKILL_END + suffix,
        encoding="utf-8",
    )

    agents = tmp_path / "AGENTS.md"
    old_agents = (
        f"# Custom Header\n\nKeep me.\n\n{AGENTS_BEGIN}\n## RepoMind\nLegacy section\n{AGENTS_END}\n"
    )
    agents.write_text(old_agents, encoding="utf-8")

    first = install_codex(tmp_path, atlas=True)
    second = install_codex(tmp_path, atlas=True)

    assert first.skill_action == "updated Lehraz Atlas-managed skill"
    assert second.skill_action == "unchanged"
    assert first.agents_action == "appended"
    assert second.agents_action == "unchanged"
    assert legacy_skill.read_text(encoding="utf-8") == legacy_skill_text
    updated_atlas = atlas_skill.read_text(encoding="utf-8")
    assert updated_atlas.startswith(prefix + ATLAS_SKILL_BEGIN)
    assert updated_atlas.endswith(ATLAS_SKILL_END + suffix)
    assert "atlas_status" in updated_atlas
    agents_text = agents.read_text(encoding="utf-8")
    assert "Keep me." in agents_text
    assert f"{AGENTS_BEGIN}\n## RepoMind\nLegacy section\n{AGENTS_END}" in agents_text
    assert agents_text.count(ATLAS_AGENTS_BEGIN) == 1
    assert agents_text.count(ATLAS_AGENTS_END) == 1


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
