"""Local configuration reference topology from compact indexed evidence."""

from __future__ import annotations

import hashlib
import json
import posixpath
from pathlib import PurePosixPath

from repomind.database import IndexDatabase
from repomind.parsers.config import CONFIG_INTELLIGENCE_EXTENSIONS, is_config_intelligence_path

CONFIG_META_KEY = "config.analysis.v1"
MAX_CONFIG_FILES = 5_000
MAX_CONFIG_RECORDS = 20_000
MAX_CONFIG_EDGES = 10_000

_RESERVED_SEGMENTS = frozenset({".git", ".repomind", "node_modules"})


def is_config_path(relative_path: str) -> bool:
    return is_config_intelligence_path(relative_path)


def config_graph_fingerprint(database: IndexDatabase) -> str:
    digest = hashlib.sha256()
    rows = database.connection.execute(
        """SELECT source_file_id, target_file_id, source_symbol_id, target_symbol_id,
                  kind, confidence, source
           FROM dependencies
           WHERE kind IN ('config-reference', 'config-schema', 'config-reader')
           ORDER BY source_file_id, target_file_id, kind, confidence, source
           LIMIT ?""",
        (MAX_CONFIG_EDGES + 1,),
    )
    for row in rows:
        digest.update(
            json.dumps(tuple(row), separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        )
        digest.update(b"\n")
    return digest.hexdigest()


def config_graph_needs_refresh(database: IndexDatabase) -> bool:
    stored = database.get_meta(CONFIG_META_KEY)
    if stored is None:
        return True
    try:
        payload = json.loads(stored)
    except (ValueError, RecursionError):
        return True
    if not isinstance(payload, dict):
        return True
    return str(payload.get("fingerprint") or "") != config_graph_fingerprint(database)


def _candidate_repo_paths(source_path: str, target_text: str) -> list[str]:
    clean_source = source_path.replace("\\", "/")
    clean_target = target_text.strip().replace("\\", "/")
    if (
        not clean_target
        or clean_target.startswith("/")
        or any(ch in clean_target for ch in ("$", "{", "}", "*", "?", "[", "]", "\x00"))
    ):
        return []
    candidates: list[str] = []
    source_dir = posixpath.dirname(clean_source)
    if source_dir:
        rel_joined = posixpath.normpath(posixpath.join(source_dir, clean_target))
        candidates.append(rel_joined)
    else:
        candidates.append(posixpath.normpath(clean_target))
    root_joined = posixpath.normpath(clean_target)
    if root_joined not in candidates and not clean_target.startswith(("./", "../")):
        candidates.append(root_joined)

    safe_candidates: list[str] = []
    for candidate in candidates:
        if candidate in {"", ".", ".."} or candidate.startswith("../") or candidate.startswith("/"):
            continue
        parts = [part for part in candidate.split("/") if part not in {"", "."}]
        if any(part in _RESERVED_SEGMENTS for part in parts):
            continue
        safe_candidates.append(candidate)
    return safe_candidates


def local_config_target(
    source_path: str,
    target_text: str,
    path_to_id: dict[str, int],
) -> int | None:
    for candidate in _candidate_repo_paths(source_path, target_text):
        target_id = path_to_id.get(candidate)
        if target_id is not None:
            return target_id
    return None


class ConfigTopology:
    """Resolve indexed config references and source-anchored config readers safely."""

    def __init__(self, database: IndexDatabase) -> None:
        self.database = database

    def edges(self) -> list[tuple[int, int, str, float, str]]:
        rows = list(
            self.database.connection.execute(
                "SELECT id, path FROM files ORDER BY path LIMIT ?",
                (MAX_CONFIG_FILES * 4,),
            )
        )
        path_to_id = {str(row["path"]): int(row["id"]) for row in rows}
        ref_rows = list(
            self.database.connection.execute(
                """SELECT r.file_id, f.path AS source_path, r.target, r.kind, r.confidence, r.evidence
                   FROM "references" r
                   JOIN files f ON f.id = r.file_id
                   WHERE r.kind IN ('config-reference', 'config-schema', 'config-reader')
                   ORDER BY r.file_id, r.id
                   LIMIT ?""",
                (MAX_CONFIG_RECORDS + 1,),
            )
        )
        edges: list[tuple[int, int, str, float, str]] = []
        seen: set[tuple[int, int, str, str]] = set()
        for row in ref_rows[:MAX_CONFIG_RECORDS]:
            if len(edges) >= MAX_CONFIG_EDGES:
                break
            source_id = int(row["file_id"])
            source_path = str(row["source_path"])
            target_text = str(row["target"])
            kind = str(row["kind"])
            evidence = str(row["evidence"])
            if kind == "config-reader":
                suffix = PurePosixPath(target_text).suffix.lower()
                if suffix not in CONFIG_INTELLIGENCE_EXTENSIONS:
                    continue
            target_id = local_config_target(source_path, target_text, path_to_id)
            if target_id is None or target_id == source_id:
                continue
            key = (source_id, target_id, kind, evidence)
            if key in seen:
                continue
            seen.add(key)
            edges.append((source_id, target_id, kind, float(row["confidence"]), evidence))
        return edges

    def save(self, edge_count: int) -> None:
        payload = {
            "version": 1,
            "edge_count": edge_count,
            "fingerprint": config_graph_fingerprint(self.database),
        }
        self.database.set_meta(
            CONFIG_META_KEY,
            json.dumps(payload, separators=(",", ":"), ensure_ascii=True),
        )


__all__ = [
    "CONFIG_META_KEY",
    "ConfigTopology",
    "MAX_CONFIG_EDGES",
    "MAX_CONFIG_FILES",
    "MAX_CONFIG_RECORDS",
    "config_graph_fingerprint",
    "config_graph_needs_refresh",
    "is_config_path",
    "local_config_target",
]
