from __future__ import annotations

import argparse
import json
import sys
import traceback
from collections.abc import Sequence
from pathlib import Path

from repomind import __version__
from repomind.audit import build_audit_report, render_audit_markdown
from repomind.config import Config
from repomind.database import IndexDatabase
from repomind.doctor import run_doctor
from repomind.errors import RepoMindError
from repomind.formatters import render_context, render_records
from repomind.freshness import FreshnessResult, ensure_index_fresh
from repomind.indexer import Indexer, IndexResult, ProgressCallback
from repomind.integration import install_codex
from repomind.map import build_repository_map, render_repository_map
from repomind.memory import memory_counts
from repomind.queries import callers, dependencies, impact, snippets, symbol_details
from repomind.repository import resolve_repository
from repomind.retrieval import ContextRetriever, fit_context_to_budget
from repomind.services import (
    memory_add as service_memory_add,
)
from repomind.services import (
    memory_list as service_memory_list,
)
from repomind.services import (
    memory_remove as service_memory_remove,
)
from repomind.services import (
    memory_show as service_memory_show,
)
from repomind.services import (
    memory_stale as service_memory_stale,
)
from repomind.services import (
    memory_validate as service_memory_validate,
)
from repomind.services import (
    stats as service_stats,
)
from repomind.services import test_impact as service_test_impact
from repomind.test_impact import TestImpactLimits, render_test_impact
from repomind.watcher import watch_repository, watchdog_available

_FORMATS = ("text", "markdown", "json")


def build_parser(*, atlas: bool = False) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lehraz-atlas" if atlas else "repomind",
        description=("Lehraz Atlas Free: " if atlas else "")
        + "Local-first persistent code context engine for AI coding agents.",
    )
    parser.set_defaults(_atlas=atlas)
    parser.add_argument("--version", action="version", version=f"Lehraz Atlas Free {__version__} (formerly RepoMind)")
    parser.add_argument(
        "--verbose", action="store_true", help="show tracebacks for unexpected errors"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="scan and initialize a repository index")
    init_parser.add_argument("path", nargs="?", default=".")
    init_parser.add_argument(
        "--force", action="store_true", help="replace an existing Lehraz Atlas Free index"
    )
    init_parser.add_argument("--format", choices=_FORMATS, default="text")

    refresh_parser = subparsers.add_parser("refresh", help="incrementally update changed files")
    _repository_argument(refresh_parser)
    refresh_parser.add_argument("--format", choices=_FORMATS, default="text")

    status_parser = subparsers.add_parser("status", help="show index and working-tree status")
    _repository_argument(status_parser)
    status_parser.add_argument("--format", choices=_FORMATS, default="text")

    stats_parser = subparsers.add_parser("stats", help="show repository intelligence metrics")
    _repository_argument(stats_parser)
    stats_parser.add_argument("--format", choices=_FORMATS, default="text")

    memory_parser = subparsers.add_parser("memory", help="manage local repository memory")
    memory_subparsers = memory_parser.add_subparsers(dest="memory_command", required=True)
    memory_add = memory_subparsers.add_parser("add", help="add explicit manual memory")
    _repository_argument(memory_add)
    memory_add.add_argument("--category", required=True)
    memory_add.add_argument("--key")
    memory_add.add_argument("--source", dest="sources", action="append", default=[])
    memory_add.add_argument("--symbol", dest="symbols", action="append", default=[])
    memory_add.add_argument("--format", choices=_FORMATS, default="text")
    memory_add.add_argument("value")

    memory_list = memory_subparsers.add_parser("list", help="list bounded repository memory")
    _repository_argument(memory_list)
    memory_list.add_argument("--category")
    memory_list.add_argument("--status", dest="status_filter")
    memory_list.add_argument("--limit", type=int, default=50)
    memory_list.add_argument("--format", choices=_FORMATS, default="text")

    memory_show = memory_subparsers.add_parser("show", help="show one memory item")
    _repository_argument(memory_show)
    memory_show.add_argument("--format", choices=_FORMATS, default="text")
    memory_show.add_argument("identifier")

    memory_remove = memory_subparsers.add_parser("remove", help="remove one memory item")
    _repository_argument(memory_remove)
    memory_remove.add_argument("--format", choices=_FORMATS, default="text")
    memory_remove.add_argument("identifier")

    memory_validate = memory_subparsers.add_parser(
        "validate", help="validate automatic memory evidence"
    )
    _repository_argument(memory_validate)
    memory_validate.add_argument("identifier", nargs="?")
    memory_validate.add_argument("--format", choices=_FORMATS, default="text")

    memory_stale = memory_subparsers.add_parser("stale", help="list memory needing review")
    _repository_argument(memory_stale)
    memory_stale.add_argument("--limit", type=int, default=50)
    memory_stale.add_argument("--format", choices=_FORMATS, default="text")

    watch_parser = subparsers.add_parser("watch", help="watch files and incrementally refresh")
    _repository_argument(watch_parser)
    watch_parser.add_argument("--debounce", type=float, default=0.5)

    map_parser = subparsers.add_parser("map", help="print a compact repository map")
    _repository_argument(map_parser)
    map_parser.add_argument("--depth", type=int)
    map_parser.add_argument("--symbols", action="store_true")
    map_parser.add_argument("--json", action="store_true", help="alias for --format json")
    map_parser.add_argument("--format", choices=_FORMATS, default="text")

    context_parser = subparsers.add_parser(
        "context", help="retrieve task-specific repository context"
    )
    context_parser.add_argument("task")
    _repository_argument(context_parser)
    context_parser.add_argument("--budget", type=int)
    context_parser.add_argument(
        "--mode", choices=("minimal", "balanced", "deep"), default="balanced"
    )
    context_parser.add_argument("--level", type=int, choices=(1, 2, 3), default=1)
    context_parser.add_argument("--explain", action="store_true", help="include ranking explanations")
    context_parser.add_argument("--format", choices=_FORMATS, default="text")

    audit_parser = subparsers.add_parser(
        "audit", help="generate a repository audit report and optional JSON output"
    )
    audit_parser.add_argument("path", nargs="?", default=".")
    audit_parser.add_argument("--task", help="task to use for the suggested AI context pack")
    audit_parser.add_argument("--output", help="write Markdown audit report to this path")
    audit_parser.add_argument("--json", dest="json_output", help="write JSON audit report to this path")
    audit_parser.add_argument(
        "--no-refresh", action="store_true", help="use the existing index without refreshing"
    )

    test_impact_parser = subparsers.add_parser(
        "test-impact",
        help="map code changes to affected areas, related tests, gaps, and test commands",
    )
    test_impact_parser.add_argument(
        "files",
        nargs="*",
        help="changed repository-relative paths (default: current working-tree changes)",
    )
    _repository_argument(test_impact_parser)
    test_impact_parser.add_argument(
        "--base", help="analyze files reported by git diff from this revision"
    )
    test_impact_parser.add_argument(
        "--max-analysis-seconds", type=float, default=10.0
    )
    test_impact_parser.add_argument("--max-graph-nodes", type=int, default=500)
    test_impact_parser.add_argument("--max-graph-edges", type=int, default=2000)
    test_impact_parser.add_argument("--max-impacted-areas", type=int, default=100)
    test_impact_parser.add_argument("--max-tests", type=int, default=50)
    test_impact_parser.add_argument("--max-commands", type=int, default=20)
    test_impact_parser.add_argument("--max-evidence", type=int, default=10)
    test_impact_parser.add_argument("--max-output-bytes", type=int, default=200_000)
    test_impact_parser.add_argument("--max-changed-files", type=int, default=200)
    test_impact_parser.add_argument("--max-path-length", type=int, default=1_000)
    test_impact_parser.add_argument("--max-test-candidates", type=int, default=5_000)
    test_impact_parser.add_argument("--max-migration-candidates", type=int, default=1_000)
    test_impact_parser.add_argument("--max-route-candidates", type=int, default=5_000)
    test_impact_parser.add_argument("--max-direct-edges-per-file", type=int, default=500)
    test_impact_parser.add_argument("--max-indirect-edges-per-file", type=int, default=500)
    test_impact_parser.add_argument("--max-impacted-candidates", type=int, default=1_000)
    test_impact_parser.add_argument("--max-relevant-test-candidates", type=int, default=500)
    test_impact_parser.add_argument("--max-evidence-candidates", type=int, default=5_000)
    test_impact_parser.add_argument("--max-command-candidates", type=int, default=100)
    test_impact_parser.add_argument("--format", choices=_FORMATS, default="text")

    for name, help_text in (
        ("symbol", "show matching symbol metadata"),
        ("callers", "show statically detected callers"),
        ("dependencies", "show outgoing file or symbol dependencies"),
        ("impact", "estimate direct, indirect, test, route, and UI impact"),
        ("snippets", "read bounded source snippets for a symbol"),
    ):
        command_parser = subparsers.add_parser(name, help=help_text)
        command_parser.add_argument("target")
        _repository_argument(command_parser)
        command_parser.add_argument("--format", choices=_FORMATS, default="text")

    doctor_parser = subparsers.add_parser("doctor", help="run actionable diagnostics")
    doctor_parser.add_argument("path", nargs="?", default=".")
    doctor_parser.add_argument("--format", choices=_FORMATS, default="text")

    install_parser = subparsers.add_parser(
        "install-codex", help="install Codex skill and AGENTS.md guidance"
    )
    install_parser.add_argument("path", nargs="?", default=".")
    install_parser.add_argument("--format", choices=_FORMATS, default="text")

    mcp_parser = subparsers.add_parser("mcp", help="run the local Lehraz Atlas Free MCP server")
    mcp_parser.add_argument("--debug", action="store_true", help="include debug details in MCP errors")
    return parser


def _repository_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--repository", "-C", default=".", help="repository path (default: current directory)"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Legacy CLI and python -m repomind entry point."""
    return _main(argv, atlas=False)


def atlas_main(argv: Sequence[str] | None = None) -> int:
    """Lehraz Atlas CLI; shares analysis and dispatch with the legacy entry point."""
    return _main(argv, atlas=True)


def _main(argv: Sequence[str] | None, *, atlas: bool) -> int:
    parser = build_parser(atlas=atlas)
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except (RepoMindError, ValueError) as exc:
        print(f"Lehraz Atlas Free error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    except Exception as exc:
        if bool(getattr(args, "verbose", False)):
            traceback.print_exc()
        else:
            print(f"Lehraz Atlas Free error: {exc}. Re-run with --verbose for details.", file=sys.stderr)
        return 1


def _dispatch(args: argparse.Namespace) -> int:
    command = str(args.command)
    if command == "init":
        root = resolve_repository(Path(args.path), require_index=False)
        index_result = Indexer(root).initialize(
            force=bool(args.force), progress=_progress_callback()
        )
        _print_index_result("initialized", index_result, str(args.format))
        return 0
    if command == "refresh":
        root = resolve_repository(Path(args.repository))
        index_result = Indexer(root).refresh(progress=_progress_callback())
        _print_index_result("refreshed", index_result, str(args.format))
        return 0
    if command == "status":
        root = resolve_repository(Path(args.repository))
        config = Config.load(root)
        with IndexDatabase(root) as database:
            detection = Indexer(root, config).detect_changes(database)
            counts = database.counts()
            integrity = database.integrity_check()
            data = {
                "repository": str(root),
                "indexed_files": counts["files"],
                "changed": len(detection.changes.modified) + len(detection.changes.renamed),
                "deleted": len(detection.changes.deleted),
                "new": len(detection.changes.created),
                "renamed": [{"from": old, "to": new} for old, new in detection.changes.renamed],
                "index_healthy": integrity == "ok",
                "symbols": counts["symbols"],
                "dependencies": counts["dependencies"],
                "memory": memory_counts(database),
                "last_refresh": database.get_meta("last_refresh_at"),
            }
        print(render_records(data, str(args.format)), end="")
        return 0
    if command == "stats":
        print(render_records(service_stats(str(args.repository)), str(args.format)), end="")
        return 0
    if command == "memory":
        memory_command = str(args.memory_command)
        if memory_command == "add":
            data = service_memory_add(
                str(args.repository),
                str(args.value),
                str(args.category),
                args.key,
                list(args.sources),
                list(args.symbols),
            )
        elif memory_command == "list":
            data = service_memory_list(
                str(args.repository),
                args.category,
                args.status_filter,
                int(args.limit),
            )
        elif memory_command == "show":
            data = service_memory_show(str(args.repository), str(args.identifier))
        elif memory_command == "remove":
            data = service_memory_remove(str(args.repository), str(args.identifier))
        elif memory_command == "validate":
            data = service_memory_validate(str(args.repository), args.identifier)
        elif memory_command == "stale":
            data = service_memory_stale(str(args.repository), int(args.limit))
        else:
            raise RepoMindError(f"Unknown memory command: {memory_command}")
        print(render_records(data, str(args.format)), end="")
        return 0
    if command == "watch":
        root = resolve_repository(Path(args.repository))
        config = Config.load(root)
        backend = "watchdog events" if watchdog_available() else "watchdog not installed"
        print(f"Watching {root} ({backend}); press Ctrl-C to stop.", file=sys.stderr)

        def on_update(result: IndexResult) -> None:
            print(
                f"Refreshed: +{len(result.changes.created)} ~{len(result.changes.modified)} "
                f"-{len(result.changes.deleted)} renames={len(result.changes.renamed)} "
                f"parsed={result.parsed_files} ({result.duration_seconds:.3f}s)",
                flush=True,
            )

        watch_repository(root, config, on_update, float(args.debounce))
        return 0
    if command == "map":
        root = resolve_repository(Path(args.repository))
        if args.depth is not None and args.depth < 1:
            raise ValueError("--depth must be at least 1")
        freshness = ensure_index_fresh(root)
        _warn_if_partial(freshness)
        with IndexDatabase(root) as database:
            items = build_repository_map(database, args.depth, bool(args.symbols))
        output_format = "json" if bool(args.json) else str(args.format)
        print(render_repository_map(items, output_format), end="")
        return 0
    if command == "context":
        root = resolve_repository(Path(args.repository))
        config = Config.load(root)
        freshness = ensure_index_fresh(root, config)
        _warn_if_partial(freshness)
        with IndexDatabase(root) as database:
            retriever = ContextRetriever(database)
            budget = retriever.resolve_budget(str(args.mode), args.budget, config.context_budget)
            package = retriever.build_context(
                str(args.task), budget, int(args.level), explain=bool(args.explain)
            )
            _, rendered = fit_context_to_budget(
                package,
                lambda value: render_context(value, str(args.format)),
                budget,
            )
        print(rendered, end="")
        return 0
    if command == "audit":
        root = resolve_repository(Path(args.path), require_index=False)
        index_path = root / ".repomind" / "index.sqlite3"
        if not index_path.is_file():
            Indexer(root).initialize(progress=_progress_callback())
        elif not bool(args.no_refresh):
            Indexer(root).refresh(progress=_progress_callback())
        with IndexDatabase(root) as database:
            report = build_audit_report(database, task=args.task)
        markdown = render_audit_markdown(report)
        output_path = Path(args.output) if args.output else None
        json_output_path = Path(args.json_output) if args.json_output else None
        if output_path is not None:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(markdown, encoding="utf-8")
        if json_output_path is not None:
            json_output_path.parent.mkdir(parents=True, exist_ok=True)
            json_output_path.write_text(json.dumps(report, indent=2, sort_keys=False), encoding="utf-8")
        if output_path is None:
            print(markdown, end="")
        else:
            data = {
                "audit": "written",
                "repository": str(root),
                "output": str(output_path),
                "json": str(json_output_path) if json_output_path else None,
            }
            print(render_records(data, "text"), end="")
        return 0
    if command == "test-impact":
        limits = TestImpactLimits(
            max_graph_nodes=int(args.max_graph_nodes),
            max_graph_edges=int(args.max_graph_edges),
            max_impacted_areas=int(args.max_impacted_areas),
            max_tests=int(args.max_tests),
            max_commands=int(args.max_commands),
            max_evidence_per_result=int(args.max_evidence),
            max_output_bytes=int(args.max_output_bytes),
            max_changed_files=int(args.max_changed_files),
            max_path_length=int(args.max_path_length),
            max_test_candidates_scanned=int(args.max_test_candidates),
            max_migration_candidates_scanned=int(args.max_migration_candidates),
            max_route_candidates_scanned=int(args.max_route_candidates),
            max_direct_edges_per_file=int(args.max_direct_edges_per_file),
            max_indirect_edges_per_file=int(args.max_indirect_edges_per_file),
            max_impacted_candidates=int(args.max_impacted_candidates),
            max_relevant_test_candidates=int(args.max_relevant_test_candidates),
            max_evidence_candidates=int(args.max_evidence_candidates),
            max_command_candidates=int(args.max_command_candidates),
            max_analysis_seconds=float(args.max_analysis_seconds),
        )
        data = service_test_impact(
            str(args.repository),
            list(args.files) or None,
            args.base,
            limits=limits,
            output_mode=(
                "pretty_json" if str(args.format) == "json" else "compact_json"
            ),
        )
        rendered = render_test_impact(
            data, str(args.format), limits.max_output_bytes
        )
        output_buffer = getattr(sys.stdout, "buffer", None)
        if output_buffer is None:
            sys.stdout.write(rendered)
        else:
            output_buffer.write(rendered.encode("utf-8"))
        return 0

    if command in {"symbol", "callers", "dependencies", "impact", "snippets"}:
        root = resolve_repository(Path(args.repository))
        freshness = ensure_index_fresh(root)
        _warn_if_partial(freshness)
        with IndexDatabase(root) as database:
            handlers = {
                "symbol": symbol_details,
                "callers": callers,
                "dependencies": dependencies,
                "impact": impact,
                "snippets": snippets,
            }
            data = handlers[command](database, str(args.target))
        print(render_records(data, str(args.format)), end="")
        return 0
    if command == "doctor":
        candidate = Path(args.path)
        try:
            root = resolve_repository(candidate)
        except RepoMindError:
            root = resolve_repository(candidate, require_index=False)
        print(render_records(run_doctor(root), str(args.format)), end="")
        return 0
    if command == "install-codex":
        atlas = bool(getattr(args, "_atlas", False))
        root = resolve_repository(Path(args.path), require_index=False)
        install_result = install_codex(root, atlas=atlas)
        next_cli = "lehraz-atlas" if atlas else "repomind"
        data = {
            "skill": {
                "path": install_result.skill_path,
                "action": install_result.skill_action,
            },
            "agents": {
                "path": install_result.agents_path,
                "action": install_result.agents_action,
            },
            "next_step": f'Run: {next_cli} context "<task>" --format markdown',
        }
        print(render_records(data, str(args.format)), end="")
        return 0
    if command == "mcp":
        from repomind.mcp import run_stdio

        run_stdio(debug=bool(args.debug), atlas=bool(getattr(args, "_atlas", False)))
        return 0
    raise RepoMindError(f"Unknown command: {command}")


def _print_index_result(action: str, result: IndexResult, output_format: str) -> None:
    data = {
        "index": action,
        "indexed_files": result.indexed_files,
        "parsed_files": result.parsed_files,
        "created": len(result.changes.created),
        "modified": len(result.changes.modified),
        "deleted": len(result.changes.deleted),
        "renamed": len(result.changes.renamed),
        "parse_errors": result.parse_errors,
        "duration_seconds": round(result.duration_seconds, 4),
        "index_bytes": result.index_bytes,
    }
    print(render_records(data, output_format), end="")


def _progress_callback() -> ProgressCallback | None:
    if not sys.stderr.isatty():
        return None

    def progress(index: int, path: str) -> None:
        print(f"\rIndexing {index}: {path[:70]:<70}", end="", file=sys.stderr, flush=True)

    return progress


def _warn_if_partial(freshness: FreshnessResult) -> None:
    if freshness.warning:
        print(f"Lehraz Atlas Free warning: {freshness.warning}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
