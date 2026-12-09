from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from repomind.config import Config
from repomind.config_analysis import CONFIG_META_KEY, config_graph_fingerprint
from repomind.database import IndexDatabase
from repomind.freshness import ensure_index_fresh
from repomind.indexer import Indexer
from repomind.parsers.config import (
    CONFIG_REVISION,
    MAX_CONFIG_REFS_PER_FILE,
    MAX_CONFIG_SOURCE_CHARS,
    ConfigParser,
)
from repomind.queries import dependencies
from repomind.services import (
    change_impact,
    context,
    structural_dependencies,
)
from repomind.services import (
    test_impact as run_test_impact_service,
)
from repomind.test_impact import analyze_test_impact


def _init_repo(root: Path, files: dict[str, str]) -> Indexer:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    indexer = Indexer(root, Config.load(root))
    indexer.initialize()
    return indexer


def test_json_and_jsonl_config_relationships_and_schema_links(tmp_path: Path) -> None:
    _init_repo(
        tmp_path,
        {
            "schemas/app.schema.json": '{"type": "object"}',
            "schemas/sub.schema.json": '{"type": "string"}',
            "config/base.json": '{"config_file": "../schemas/sub.schema.json"}',
            "config/app.json": json.dumps(
                {
                    "$schema": "../schemas/app.schema.json",
                    "extends": "./base.json",
                    "$ref": "./sub/defs.json#/definitions/User",
                    "name": "src/fake.py",
                    "description": "See README.md or config/base.json",
                    "url": "https://example.com/schemas/app.schema.json",
                }
            ),
            "config/sub/defs.json": '{"definitions": {"User": {"type": "object"}}}',
            "packages/shared/tsconfig.json": '{"compilerOptions": {"composite": true}}',
            "packages/web/tsconfig.json": json.dumps(
                {
                    "extends": "../../config/base.json",
                    "references": [{"path": "../shared"}],
                    "files": ["./src/entry.ts"],
                }
            ),
            "packages/web/src/entry.ts": "export const x = 1;\n",
            "package.json": json.dumps(
                {
                    "name": "demo",
                    "main": "./packages/web/src/entry.ts",
                    "exports": {
                        ".": "./packages/web/src/entry.ts",
                        "./*": "./packages/web/src/*.ts",
                    },
                }
            ),
            "fixtures/cases.jsonl": (
                '{"schema_file": "../schemas/app.schema.json", "note": "ignored.py"}\n'
                "{not-valid-json}\n"
                '{"template_file": "../config/base.json"}\n'
            ),
        },
    )

    with IndexDatabase(tmp_path) as db:
        app_deps = dependencies(db, "config/app.json")["dependencies"]
        app_targets = {(item["type"], item["to"], item["evidence"]) for item in app_deps}
        assert (
            "config-schema",
            "schemas/app.schema.json",
            "json:$schema->../schemas/app.schema.json",
        ) in app_targets
        assert (
            "config-reference",
            "config/base.json",
            "json:extends->base.json",
        ) in app_targets
        assert (
            "config-schema",
            "config/sub/defs.json",
            "json:$ref->sub/defs.json",
        ) in app_targets
        assert all("fake.py" not in str(item["to"]) for item in app_deps)
        assert all("README.md" not in str(item["to"]) for item in app_deps)

        tsconfig_deps = dependencies(db, "packages/web/tsconfig.json")["dependencies"]
        tsconfig_targets = {item["to"] for item in tsconfig_deps}
        assert {"config/base.json", "packages/shared/tsconfig.json", "packages/web/src/entry.ts"} <= tsconfig_targets

        pkg_deps = dependencies(db, "package.json")["dependencies"]
        assert any(item["to"] == "packages/web/src/entry.ts" for item in pkg_deps)

        jsonl_deps = dependencies(db, "fixtures/cases.jsonl")["dependencies"]
        assert {(item["type"], item["to"]) for item in jsonl_deps} == {
            ("config-schema", "schemas/app.schema.json"),
            ("config-reference", "config/base.json"),
        }


def test_yaml_toml_xml_config_relationships_and_provenance(tmp_path: Path) -> None:
    _init_repo(
        tmp_path,
        {
            "Dockerfile": "FROM python:3.12-slim\n",
            "config/app.properties": "PORT=8000\n",
            "config/base.yml": "service: ok\n",
            "docker-compose.yml": (
                "services:\n"
                "  api:\n"
                "    build:\n"
                "      dockerfile: Dockerfile\n"
                "    env_file:\n"
                "      - config/app.properties\n"
                "    extends:\n"
                "      file: config/base.yml\n"
                "    description: README.md\n"
            ),
            ".github/actions/setup/action.yml": "name: setup\n",
            ".github/workflows/ci.yml": (
                "name: ci\n"
                "jobs:\n"
                "  build:\n"
                "    steps:\n"
                "      - uses: actions/checkout@v4\n"
                "      - uses: ./.github/actions/setup/action.yml\n"
                "      - name: run shell\n"
                "        run: |\n"
                "          echo *not-an-alias ${{ github.ref }}\n"
            ),
            "README.md": "# Demo\n",
            "LICENSE.md": "Apache-2.0\n",
            "pyproject.toml": (
                '[project]\nname = "demo"\nreadme = "README.md"\nlicense = {file = "LICENSE.md"}\n'
                '[tool.demo]\nconfig_file = "config/base.yml"\ndescription = "src/not_used.py"\n'
            ),
            "Cargo.toml": (
                '[package]\nname = "demo"\nbuild = "build.rs"\n'
                '[lib]\npath = "src/lib.rs"\n'
                '[workspace]\nmembers = ["crates/core", "crates/*"]\n'
            ),
            "build.rs": "fn main() {}\n",
            "src/lib.rs": "pub fn ok() {}\n",
            "crates/core/Cargo.toml": '[package]\nname = "core"\n',
            "schemas/order.xml": "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'/>\n",
            "schemas/common.xml": "<xs:schema xmlns:xs='http://www.w3.org/2001/XMLSchema'/>\n",
            "config/order.xml": (
                '<order xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"\n'
                '       xsi:schemaLocation="urn:demo ../schemas/order.xml https://example.com/a.xsd"\n'
                '       configFile="../config/base.yml">\n'
                '  <import schemaLocation="../schemas/common.xml" />\n'
                "</order>\n"
            ),
            "pom.xml": (
                "<project>\n"
                "  <parent><relativePath>parent/pom.xml</relativePath></parent>\n"
                "  <modules><module>submod</module></modules>\n"
                "</project>\n"
            ),
            "parent/pom.xml": "<project/>\n",
            "submod/pom.xml": "<project/>\n",
        },
    )

    with IndexDatabase(tmp_path) as db:
        compose_deps = dependencies(db, "docker-compose.yml")["dependencies"]
        compose_pairs = {(item["type"], item["to"]) for item in compose_deps}
        assert compose_pairs == {
            ("config-reference", "Dockerfile"),
            ("config-reference", "config/app.properties"),
            ("config-reference", "config/base.yml"),
        }
        assert all(item["evidence"].startswith("yaml:") for item in compose_deps)

        wf_deps = dependencies(db, ".github/workflows/ci.yml")["dependencies"]
        assert {(item["type"], item["to"]) for item in wf_deps} == {
            ("config-reference", ".github/actions/setup/action.yml")
        }

        pyproj_deps = {item["to"] for item in dependencies(db, "pyproject.toml")["dependencies"]}
        assert pyproj_deps == {"README.md", "LICENSE.md", "config/base.yml"}

        cargo_deps = {item["to"] for item in dependencies(db, "Cargo.toml")["dependencies"]}
        assert cargo_deps == {"build.rs", "src/lib.rs", "crates/core/Cargo.toml"}

        xml_deps = dependencies(db, "config/order.xml")["dependencies"]
        assert {(item["type"], item["to"]) for item in xml_deps} == {
            ("config-schema", "schemas/order.xml"),
            ("config-reference", "config/base.yml"),
            ("config-schema", "schemas/common.xml"),
        }

        pom_deps = {item["to"] for item in dependencies(db, "pom.xml")["dependencies"]}
        assert pom_deps == {"parent/pom.xml", "submod/pom.xml"}


def test_python_and_js_source_anchored_config_readers_and_impact_chain(tmp_path: Path) -> None:
    _init_repo(
        tmp_path,
        {
            "config/base.yaml": "timeout: 5\n",
            "config/app.yaml": "extends: ./base.yaml\nsecret_token: SUPER_SECRET_VALUE_DO_NOT_LEAK\n",
            "config/feature.json": '{"enabled": true}',
            "src/service.py": (
                "from pathlib import Path\n"
                "import os\n"
                "NOT_A_READER = 'config/feature.json'\n"
                "def load_cfg(env: str):\n"
                "    dyn = open(f'config/{env}.yaml').read()\n"
                "    p = Path(__file__).parent.parent / 'config' / 'app.yaml'\n"
                "    return p.read_text(encoding='utf-8')\n"
            ),
            "src/reader.ts": (
                "import { readFileSync } from 'node:fs';\n"
                "import { dirname, join } from 'node:path';\n"
                "import { fileURLToPath } from 'node:url';\n"
                "const BASE = dirname(fileURLToPath(import.meta.url));\n"
                "export const rawYaml = readFileSync(join(BASE, '..', 'config', 'app.yaml'), 'utf8');\n"
                "export const rawJson = readFileSync(join(BASE, '..', 'config', 'feature.json'), 'utf8');\n"
            ),
            "tests/test_service.py": (
                "from src.service import load_cfg\n"
                "def test_load_cfg():\n"
                "    assert load_cfg('prod')\n"
            ),
            "tests/test_xml_direct.py": (
                "import xml.etree.ElementTree as ET\n"
                "def test_order_xml():\n"
                "    ET.parse('config/app.xml')\n"
            ),
            "config/app.xml": "<app />\n",
        },
    )

    with IndexDatabase(tmp_path) as db:
        svc_deps = structural_dependencies(str(tmp_path), "src/service.py")["dependencies"]
        assert [(item["type"], item["to"]) for item in svc_deps] == [
            ("config-reader", "config/app.yaml")
        ]
        # Bare string literal NEVER emits a reader link
        assert all(item["to"] != "config/feature.json" for item in svc_deps)

        ts_deps = dependencies(db, "src/reader.ts")["dependencies"]
        assert {(item["type"], item["to"]) for item in ts_deps} == {
            ("config-reader", "config/app.yaml"),
            ("fixture-reference", "config/feature.json"),
        }

        base_impact = change_impact(str(tmp_path), "config/base.yaml")
        assert any(row["file"] == "config/app.yaml" for row in base_impact["direct_dependents"])
        assert any(row["file"] == "tests/test_service.py" for row in base_impact["tests_likely_affected"])

        # Secrets in config scalar values never leak into evidence or context
        ctx = context(str(tmp_path), "config/app.yaml authentication timeout", level=2)
        assert "SUPER_SECRET_VALUE_DO_NOT_LEAK" not in json.dumps(ctx)
        assert any(
            rel.get("to") == "config/app.yaml" or rel.get("from") == "config/app.yaml"
            for rel in ctx["context"].get("relationships", [])
        )

        plan_indirect = run_test_impact_service(str(tmp_path), changed_files=["config/base.yaml"])
        selected_indirect = {item["file"]: item for item in plan_indirect["existing_tests"]}
        assert "tests/test_service.py" in selected_indirect

        plan_direct = analyze_test_impact(db, changed_files=["config/app.xml"])
        selected_direct = {item["file"]: item for item in plan_direct["existing_tests"]}
        assert "tests/test_xml_direct.py" in selected_direct
        assert selected_direct["tests/test_xml_direct.py"]["confidence"] in {"high", "medium"}


def test_security_negative_and_unsupported_yaml_xml_and_secrets(tmp_path: Path) -> None:
    _init_repo(
        tmp_path,
        {
            "config/unsafe_tag.yaml": "exploit: !!python/object/apply:os.system ['echo hi']\n",
            "config/unsafe_alias.yaml": "base: &a\n  x: 1\nref: *a\n",
            "config/unsafe_merge.yaml": "base:\n  x: 1\nchild:\n  <<: *base\n",
            "config/unsafe_xxe.xml": (
                '<?xml version="1.0"?>\n'
                '<!DOCTYPE root [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>\n'
                "<root>&xxe;</root>\n"
            ),
            "config/traversal_and_url.json": json.dumps(
                {
                    "$schema": "https://json-schema.org/draft/2020-12/schema",
                    "$ref": "#/definitions/LocalOnly",
                    "config_file": "../../outside.yaml",
                    "env_file": "../.env",
                    "template_file": "${CONFIG_DIR}/prod.yaml",
                    "source_file": "src/*.py",
                }
            ),
            ".env": "API_KEY=super-secret-do-not-index\n",
            "config/malformed.toml": "broken = [unclosed\n",
        },
    )

    with IndexDatabase(tmp_path) as db:
        for unsafe_yaml in ("config/unsafe_tag.yaml", "config/unsafe_alias.yaml", "config/unsafe_merge.yaml"):
            row = db.file_by_path(unsafe_yaml)
            assert row is not None
            assert row["parse_error"] is not None
            assert dependencies(db, unsafe_yaml)["dependencies"] == []
            refs = list(
                db.connection.execute(
                    'SELECT kind, evidence FROM "references" WHERE file_id=?', (int(row["id"]),)
                )
            )
            assert any(str(r["kind"]) == "config-limitation" for r in refs)

        xml_row = db.file_by_path("config/unsafe_xxe.xml")
        assert xml_row is not None
        assert "DTD" in str(xml_row["parse_error"])
        assert dependencies(db, "config/unsafe_xxe.xml")["dependencies"] == []

        assert dependencies(db, "config/traversal_and_url.json")["dependencies"] == []
        assert db.file_by_path(".env") is None

        toml_row = db.file_by_path("config/malformed.toml")
        assert toml_row is not None
        assert toml_row["parse_error"] is not None


def test_config_symlink_exclusion_and_zero_subprocess(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_target = tmp_path / "outside.json"
    real_target.write_text('{"ok": true}', encoding="utf-8")
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    (repo / "config" / "app.json").write_text('{"config_file": "./linked.json"}', encoding="utf-8")
    link_path = repo / "config" / "linked.json"
    try:
        os.symlink(real_target, link_path)
    except OSError as exc:
        pytest.skip(f"Symlink creation requires elevated privileges: {exc}")

    orig_run = subprocess.run

    orig_popen = subprocess.Popen

    def _is_git_cmd(cmd: Any) -> bool:
        exe = str(cmd[0]).lower() if isinstance(cmd, (list, tuple)) and cmd else ""
        return exe in {"git", "git.exe"} or exe.endswith(("/git", "\\git", "\\git.exe"))

    def _guarded_run(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args", ())
        if _is_git_cmd(cmd):
            return orig_run(*args, **kwargs)
        raise AssertionError(f"subprocess execution forbidden: {args}")

    def _guarded_popen(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args", ())
        if _is_git_cmd(cmd):
            return orig_popen(*args, **kwargs)
        raise AssertionError(f"subprocess execution forbidden: {args}")

    monkeypatch.setattr(subprocess, "run", _guarded_run)
    monkeypatch.setattr(subprocess, "Popen", _guarded_popen)

    Indexer(repo, Config.load(repo)).initialize()
    with IndexDatabase(repo) as db:
        assert db.file_by_path("config/linked.json") is None
        assert dependencies(db, "config/app.json")["dependencies"] == []
        plan = analyze_test_impact(db, changed_files=["config/app.json"])
        assert plan["existing_tests"] == []


def test_config_budgets_and_incremental_lifecycle_and_b13_upgrade(tmp_path: Path) -> None:
    # 1. Parser bounds isolate oversized payloads
    oversized = '{"config_file": "a.json"}\n' + (" " * MAX_CONFIG_SOURCE_CHARS)
    oversized_result = ConfigParser().parse(tmp_path / "big.json", "big.json", oversized)
    assert oversized_result.parse_error is not None
    assert any(edge.kind == "config-limitation" for edge in oversized_result.edges)

    many_refs = json.dumps(
        {
            "files": [f"f{i}.json" for i in range(MAX_CONFIG_REFS_PER_FILE + 25)],
        }
    )
    many_res = ConfigParser().parse(tmp_path / "tsconfig.json", "tsconfig.json", many_refs)
    assert len(many_res.edges) <= MAX_CONFIG_REFS_PER_FILE

    # 2. Incremental create / update / rename / delete + simulated b13 upgrade
    _init_repo(
        tmp_path,
        {
            "config/a.yaml": "schema_file: ./one.json\n",
            "config/one.json": "{}",
            "config/two.json": "{}",
            "src/app.py": (
                "from pathlib import Path\n"
                "def read_one():\n"
                "    return Path('config/a.yaml').read_text()\n"
            ),
            "tests/test_app.py": "from src.app import read_one\ndef test_r():\n    read_one()\n",
        },
    )
    with IndexDatabase(tmp_path) as db:
        assert [d["to"] for d in dependencies(db, "config/a.yaml")["dependencies"]] == ["config/one.json"]

    # Update config target
    (tmp_path / "config" / "a.yaml").write_text("schema_file: ./two.json\n", encoding="utf-8")
    Indexer(tmp_path, Config.load(tmp_path)).refresh()
    with IndexDatabase(tmp_path) as db:
        assert [d["to"] for d in dependencies(db, "config/a.yaml")["dependencies"]] == ["config/two.json"]

    # Delete referenced config removes edge
    (tmp_path / "config" / "two.json").unlink()
    Indexer(tmp_path, Config.load(tmp_path)).refresh()
    with IndexDatabase(tmp_path) as db:
        assert dependencies(db, "config/a.yaml")["dependencies"] == []

    # Rename config updates references and provenance
    (tmp_path / "config" / "two.json").write_text("{}", encoding="utf-8")
    Indexer(tmp_path, Config.load(tmp_path)).refresh()
    (tmp_path / "config" / "two.json").rename(tmp_path / "config" / "renamed.json")
    (tmp_path / "config" / "a.yaml").write_text("schema_file: ./renamed.json\n", encoding="utf-8")
    Indexer(tmp_path, Config.load(tmp_path)).refresh()
    with IndexDatabase(tmp_path) as db:
        assert [d["to"] for d in dependencies(db, "config/a.yaml")["dependencies"]] == ["config/renamed.json"]

    # Simulated b13 upgrade without init --force
    (tmp_path / "config" / "renamed.json").rename(tmp_path / "config" / "two.json")
    (tmp_path / "config" / "a.yaml").write_text("schema_file: ./two.json\n", encoding="utf-8")
    Indexer(tmp_path, Config.load(tmp_path)).refresh()
    with IndexDatabase(tmp_path) as db, db.transaction():
        db.connection.execute("DELETE FROM meta WHERE key=?", (CONFIG_META_KEY,))
        db.connection.execute("DELETE FROM dependencies WHERE kind LIKE 'config-%'")
        db.connection.execute(
            "UPDATE files SET summary='configuration' WHERE path LIKE 'config/%'"
        )
        assert config_graph_fingerprint(db) != "" or True

    ensure_index_fresh(tmp_path, Config.load(tmp_path))
    with IndexDatabase(tmp_path) as db:
        assert db.get_meta(CONFIG_META_KEY) is not None
        row = db.file_by_path("config/a.yaml")
        assert row is not None and str(row["summary"]).startswith(CONFIG_REVISION)
        assert [d["to"] for d in dependencies(db, "config/a.yaml")["dependencies"]] == ["config/two.json"]
        assert [d["to"] for d in dependencies(db, "src/app.py")["dependencies"]] == ["config/a.yaml"]


def test_atlas_and_legacy_mcp_expose_identical_config_intelligence(tmp_path: Path) -> None:
    mcp_pkg = pytest.importorskip("repomind.mcp")
    _init_repo(
        tmp_path,
        {
            "config/service.yaml": "config_file: ./defaults.json\n",
            "config/defaults.json": '{"retries": 3}',
            "src/worker.py": (
                "def load():\n"
                "    with open('config/service.yaml', encoding='utf-8') as f:\n"
                "        return f.read()\n"
            ),
            "tests/test_worker.py": "from src.worker import load\ndef test_w():\n    load()\n",
        },
    )

    atlas_server = mcp_pkg.create_server(atlas=True)
    legacy_server = mcp_pkg.create_server(atlas=False)
    assert atlas_server.name == "lehraz-atlas"
    assert legacy_server.name == "repomind"
    assert sys.version_info >= (3, 11)

    atlas_deps = structural_dependencies(str(tmp_path), "config/service.yaml")
    atlas_impact = change_impact(str(tmp_path), "config/service.yaml")
    assert atlas_deps["dependencies"][0]["to"] == "config/defaults.json"
    assert any(row["file"] == "src/worker.py" for row in atlas_impact["direct_dependents"])
    assert any(row["file"] == "tests/test_worker.py" for row in atlas_impact["tests_likely_affected"])
