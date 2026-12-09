from __future__ import annotations

import ast
import posixpath
from pathlib import Path
from typing import Any

from repomind.models import EdgeCandidate, ImportRecord, ParseResult, Route, Symbol
from repomind.parsers.config import is_config_intelligence_path, sanitize_config_target

_MAX_PYTHON_PATH_EXPR_DEPTH = 8


def _name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = _name(node.value)
        return f"{left}.{node.attr}" if left else node.attr
    if isinstance(node, ast.Subscript):
        return _name(node.value)
    try:
        return ast.unparse(node)
    except Exception:
        return "unknown"


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    try:
        args = ast.unparse(node.args)
        returns = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
    except Exception:
        args, returns = "...", ""
    return f"{prefix} {node.name}({args}){returns}"


class PythonParser:
    languages = frozenset({"python"})

    def parse(self, path: Path, relative_path: str, source: str) -> ParseResult:
        result = ParseResult()
        if source.startswith("\ufeff"):
            source = source[1:]
        try:
            tree = ast.parse(source, filename=relative_path, type_comments=True)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
            result.parse_error = f"{type(exc).__name__}: {exc}"
            result.summary = "Python source (parse error; indexed as file only)"
            return result
        visitor = _PythonVisitor(result)
        try:
            visitor.visit(tree)
        except (RecursionError, MemoryError) as exc:
            # Do not retain incomplete symbols/edges from an interrupted traversal.
            return ParseResult(
                parse_error=f"{type(exc).__name__}: {exc}",
                summary="Python source (parse error; indexed as file only)",
            )
        counts: dict[str, int] = {}
        for symbol in result.symbols:
            counts[symbol.kind] = counts.get(symbol.kind, 0) + 1
        result.summary = ", ".join(
            f"{count} {kind}{'' if count == 1 else 's'}" for kind, count in sorted(counts.items())
        )
        return result


class _PythonVisitor(ast.NodeVisitor):
    def __init__(self, result: ParseResult) -> None:
        self.result = result
        self.parents: list[str] = []
        self.current_callable: list[str] = []
        self._path_vars: list[dict[str, str | None]] = [{}]

    def _current_path_vars(self) -> dict[str, str | None]:
        merged: dict[str, str | None] = {}
        for scope in self._path_vars:
            merged.update(scope)
        return merged

    def _qualified(self, name: str) -> str:
        return ".".join([*self.parents, name])

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.result.imports.append(ImportRecord(alias.name, None, alias.asname, node.lineno))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = "." * node.level + (node.module or "")
        for alias in node.names:
            self.result.imports.append(
                ImportRecord(module, alias.name, alias.asname, node.lineno, bool(node.level))
            )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified = self._qualified(node.name)
        bases = [_name(base) for base in node.bases]
        signature = f"class {node.name}({', '.join(bases)})" if bases else f"class {node.name}"
        self.result.symbols.append(
            Symbol(
                name=node.name,
                qualified_name=qualified,
                kind="class",
                signature=signature,
                line_start=node.lineno,
                line_end=node.end_lineno or node.lineno,
                exported=not node.name.startswith("_"),
                parent=".".join(self.parents) or None,
                documentation=(ast.get_docstring(node) or "")[:400] or None,
            )
        )
        for base in bases:
            self.result.edges.append(
                EdgeCandidate("inherits", qualified, base, node.lineno, 0.9, f"class base {base}")
            )
        self.parents.append(node.name)
        self.generic_visit(node)
        self.parents.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified = self._qualified(node.name)
        kind = "method" if self.parents else "function"
        decorators = [
            _name(item.func if isinstance(item, ast.Call) else item) for item in node.decorator_list
        ]
        decorated_signature = _signature(node)
        if decorators:
            decorated_signature = f"@{', @'.join(decorators)} {decorated_signature}"
        self.result.symbols.append(
            Symbol(
                name=node.name,
                qualified_name=qualified,
                kind=kind,
                signature=decorated_signature,
                line_start=node.lineno,
                line_end=node.end_lineno or node.lineno,
                exported=not node.name.startswith("_") and not self.parents,
                parent=".".join(self.parents) or None,
                documentation=(ast.get_docstring(node) or "")[:400] or None,
            )
        )
        self._extract_routes(node, qualified)
        self.current_callable.append(qualified)
        self._path_vars.append({})
        # Visit decorators/defaults and body while preserving the callable scope.
        self.generic_visit(node)
        self._path_vars.pop()
        self.current_callable.pop()

    def _extract_routes(self, node: ast.FunctionDef | ast.AsyncFunctionDef, qualified: str) -> None:
        methods = {"get", "post", "put", "patch", "delete", "options", "head", "route", "websocket"}
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            decorator_name = _name(decorator.func)
            method = decorator_name.rsplit(".", 1)[-1].lower()
            if method not in methods or not decorator.args:
                continue
            first = decorator.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                self.result.routes.append(
                    Route(method.upper(), first.value, qualified, node.lineno, 0.95)
                )
                self.result.edges.append(
                    EdgeCandidate(
                        "route-handler", None, qualified, node.lineno, 0.95, decorator_name
                    )
                )

    def visit_Call(self, node: ast.Call) -> None:
        target = _name(node.func)
        if target and self.current_callable:
            self.result.edges.append(
                EdgeCandidate(
                    "calls",
                    self.current_callable[-1],
                    target,
                    getattr(node, "lineno", None),
                    0.7 if "." in target else 0.6,
                    f"call expression {target}",
                )
            )
        self._extract_config_reader(node)
        self.generic_visit(node)

    def _extract_config_reader(self, node: ast.Call) -> None:
        lineno = getattr(node, "lineno", None)
        path_expr: ast.AST | None = None
        call_label = ""
        if isinstance(node.func, ast.Name) and node.func.id == "open" and node.args:
            path_expr = node.args[0]
            call_label = "open"
        elif isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            receiver = _name(node.func.value)
            if attr in {"read_text", "read_bytes", "open"}:
                path_expr = node.func.value
                call_label = f"Path.{attr}"
            elif attr == "parse" and receiver.endswith(("ET", "ElementTree")) and node.args:
                path_expr = node.args[0]
                call_label = "ElementTree.parse"
        if path_expr is None:
            return
        resolved = _static_python_path(path_expr, 0, self._current_path_vars())
        if resolved is None or not is_config_intelligence_path(resolved):
            return
        safe_target = sanitize_config_target(resolved)
        if safe_target is None:
            return
        self.result.edges.append(
            EdgeCandidate(
                "config-reader",
                None,
                safe_target,
                lineno,
                0.9,
                f"python-reader:{call_label}->{safe_target}",
            )
        )

    def visit_Assign(self, node: ast.Assign) -> None:
        if not self.parents and not self.current_callable:
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    self.result.symbols.append(
                        Symbol(
                            target.id,
                            target.id,
                            "constant",
                            target.id,
                            node.lineno,
                            node.end_lineno or node.lineno,
                            True,
                        )
                    )
        resolved_rhs = _static_python_path(node.value, 0, self._current_path_vars())
        for target in node.targets:
            if isinstance(target, ast.Name):
                self._path_vars[-1][target.id] = resolved_rhs
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if (
            not self.parents
            and not self.current_callable
            and isinstance(node.target, ast.Name)
            and node.target.id.isupper()
        ):
            annotation: Any = node.annotation
            self.result.symbols.append(
                Symbol(
                    node.target.id,
                    node.target.id,
                    "constant",
                    f"{node.target.id}: {_name(annotation)}",
                    node.lineno,
                    node.end_lineno or node.lineno,
                    True,
                )
            )
        if isinstance(node.target, ast.Name):
            self._path_vars[-1][node.target.id] = (
                _static_python_path(node.value, 0, self._current_path_vars())
                if node.value is not None
                else None
            )
        self.generic_visit(node)


def _join_static_segments(parts: list[str]) -> str | None:
    if not parts or any(part.startswith("/") for part in parts[1:]):
        return None
    joined = posixpath.normpath("/".join(part for part in parts if part))
    return joined if joined and joined != "." else None


def _is_file_dir_anchor(node: ast.AST, depth: int) -> str | None:
    """Return '.' for dirname(__file__) / Path(__file__).parent or '../' per parent hop."""
    if depth > _MAX_PYTHON_PATH_EXPR_DEPTH:
        return None
    if isinstance(node, ast.Name) and node.id == "__file__":
        return "__file__"
    if isinstance(node, ast.Call):
        func_name = _name(node.func)
        if (
            func_name in {"os.path.dirname", "dirname"}
            and len(node.args) == 1
            and not node.keywords
        ):
            inner = _is_file_dir_anchor(node.args[0], depth + 1)
            if inner in {"__file__", "."}:
                return "."
            if inner is not None:
                return posixpath.normpath(posixpath.join(inner, ".."))
        if func_name in {"os.path.abspath", "abspath", "Path", "pathlib.Path"} and len(node.args) == 1:
            return _is_file_dir_anchor(node.args[0], depth + 1)
        if (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "resolve"
            and not node.args
            and not node.keywords
        ):
            return _is_file_dir_anchor(node.func.value, depth + 1)
    if isinstance(node, ast.Attribute) and node.attr == "parent":
        inner = _is_file_dir_anchor(node.value, depth + 1)
        if inner == "__file__":
            return "."
        if inner is not None:
            return posixpath.normpath(posixpath.join(inner, ".."))
    return None


def _static_python_path(
    node: ast.AST,
    depth: int,
    path_vars: dict[str, str | None] | None = None,
) -> str | None:
    if depth > _MAX_PYTHON_PATH_EXPR_DEPTH:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        if node.id != "__file__" and path_vars is not None:
            return path_vars.get(node.id)
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        left = _static_python_path(node.left, depth + 1, path_vars)
        right = _static_python_path(node.right, depth + 1, path_vars)
        if left is None or right is None or right.startswith("/"):
            return None
        return _join_static_segments([left, right])
    if isinstance(node, ast.Call):
        func_name = _name(node.func)
        if func_name in {"Path", "pathlib.Path", "PurePosixPath", "pathlib.PurePosixPath"}:
            if not node.args or node.keywords:
                return None
            parts: list[str] = []
            for arg in node.args:
                part = _static_python_path(arg, depth + 1, path_vars)
                if part is None:
                    return None
                parts.append(part)
            return _join_static_segments(parts)
        if func_name in {"os.path.join", "join"} and node.args and not node.keywords:
            parts = []
            for index, arg in enumerate(node.args):
                if index == 0:
                    anchor = _is_file_dir_anchor(arg, depth + 1)
                    if anchor in {".", ".."} or (anchor and anchor.startswith("..")):
                        parts.append(anchor)
                        continue
                part = _static_python_path(arg, depth + 1, path_vars)
                if part is None:
                    return None
                parts.append(part)
            return _join_static_segments(parts)
    anchor = _is_file_dir_anchor(node, depth + 1)
    if anchor in {".", ".."} or (anchor and anchor.startswith("..")):
        return anchor
    return None
