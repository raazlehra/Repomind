"""Bounded, safe static configuration parser for JSON, JSONL, YAML, YML, TOML, and XML."""

from __future__ import annotations

import json
import posixpath
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import Any

from repomind.models import EdgeCandidate, ParseResult

CONFIG_REVISION = "Config[b14-stage-b]:"
CONFIG_INTELLIGENCE_EXTENSIONS = frozenset({".json", ".jsonl", ".yaml", ".yml", ".toml", ".xml"})

MAX_CONFIG_SOURCE_CHARS = 256_000
MAX_CONFIG_REFS_PER_FILE = 128
MAX_CONFIG_DEPTH = 16
MAX_JSONL_LINES = 500
MAX_YAML_LINES = 4_000
MAX_XML_ELEMENTS = 10_000
MAX_CONFIG_PATH_CHARS = 1_000

SCHEMA_REFERENCE_KEYS = frozenset(
    {
        "$schema",
        "$ref",
        "schema_file",
        "schemaFile",
        "schemaLocation",
        "noNamespaceSchemaLocation",
    }
)

EXPLICIT_FILE_REFERENCE_KEYS = frozenset(
    {
        "$schema",
        "$ref",
        "extends",
        "config_file",
        "configFile",
        "schema_file",
        "schemaFile",
        "template_file",
        "templateFile",
        "fixture_file",
        "fixtureFile",
        "source_file",
        "sourceFile",
        "entry_file",
        "entryFile",
        "include_file",
        "includeFile",
        "input_file",
        "inputFile",
        "output_file",
        "outputFile",
        "script_file",
        "scriptFile",
        "env_file",
        "envFile",
    }
)

_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_XML_UNSAFE_DECL_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST)\b", re.IGNORECASE)
_XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
_XI_NS = "http://www.w3.org/2001/XInclude"

_SECRET_BASENAMES = frozenset(
    {
        ".env",
        ".npmrc",
        ".pypirc",
        ".netrc",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
    }
)
_SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")
_RESERVED_SEGMENTS = frozenset({".git", ".repomind", "node_modules"})


def is_config_intelligence_path(relative_path: str) -> bool:
    name = PurePosixPath(relative_path.replace("\\", "/")).name
    if name in {"go.mod", "go.work"}:
        return False
    return PurePosixPath(name).suffix.lower() in CONFIG_INTELLIGENCE_EXTENSIONS


def _is_secret_target_name(target: str) -> bool:
    name = PurePosixPath(target).name.lower()
    if not name:
        return True
    if name in _SECRET_BASENAMES or name.startswith(".env."):
        return True
    return name.endswith(_SECRET_SUFFIXES)


def sanitize_config_target(
    raw: str,
    *,
    allow_fragment: bool = False,
    require_relative_dot: bool = False,
) -> str | None:
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if not value or len(value) > MAX_CONFIG_PATH_CHARS:
        return None
    if value.startswith("#"):
        return None
    if allow_fragment and "#" in value:
        value = value.split("#", 1)[0].strip()
        if not value:
            return None
    if any(ch in value for ch in ("$", "{", "}", "*", "?", "[", "]", "\\", "\x00", "\n", "\r", "\t")):
        return None
    if value.startswith("/"):
        return None
    lower = value.lower()
    if "://" in lower or _SCHEME_RE.match(value):
        return None
    if require_relative_dot and not (value.startswith("./") or value.startswith("../")):
        return None
    normalized = posixpath.normpath(value)
    if not normalized or normalized == ".":
        return None
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if any(part in _RESERVED_SEGMENTS for part in parts):
        return None
    if _is_secret_target_name(normalized):
        return None
    return normalized


class _RefCollector:
    def __init__(self, fmt: str) -> None:
        self.fmt = fmt
        self.edges: list[EdgeCandidate] = []
        self._seen: set[tuple[str, str, str]] = set()

    def add(
        self,
        key_path: str,
        raw_value: Any,
        *,
        line: int | None = None,
        kind: str | None = None,
        allow_fragment: bool = False,
        require_relative_dot: bool = False,
        suffix_if_dir: str | None = None,
    ) -> None:
        if not isinstance(raw_value, str) or len(self.edges) >= MAX_CONFIG_REFS_PER_FILE:
            return
        candidate = raw_value.strip()
        if suffix_if_dir and candidate and not candidate.endswith(suffix_if_dir):
            candidate = candidate.rstrip("/") + "/" + suffix_if_dir
        target = sanitize_config_target(
            candidate,
            allow_fragment=allow_fragment,
            require_relative_dot=require_relative_dot,
        )
        if target is None:
            return
        leaf = key_path.rsplit(".", 1)[-1]
        edge_kind = kind or ("config-schema" if leaf in SCHEMA_REFERENCE_KEYS else "config-reference")
        dedup = (edge_kind, key_path, target)
        if dedup in self._seen:
            return
        self._seen.add(dedup)
        confidence = 0.95 if edge_kind == "config-schema" else 0.9
        self.edges.append(
            EdgeCandidate(
                kind=edge_kind,
                source_symbol=None,
                target=target,
                line=line,
                confidence=confidence,
                evidence=f"{self.fmt}:{key_path}->{target}",
            )
        )


def _walk_allowlisted(
    value: Any,
    key_path: str,
    collector: _RefCollector,
    depth: int,
    *,
    line: int | None = None,
) -> None:
    if depth > MAX_CONFIG_DEPTH or len(collector.edges) >= MAX_CONFIG_REFS_PER_FILE:
        return
    if isinstance(value, dict):
        for raw_key, child in value.items():
            key = str(raw_key)
            next_path = f"{key_path}.{key}" if key_path else key
            if key in EXPLICIT_FILE_REFERENCE_KEYS:
                allow_frag = key in {"$ref", "$schema"}
                if isinstance(child, str):
                    collector.add(next_path, child, line=line, allow_fragment=allow_frag)
                elif isinstance(child, list):
                    for item in child:
                        if isinstance(item, str):
                            collector.add(next_path, item, line=line, allow_fragment=allow_frag)
            _walk_allowlisted(child, next_path, collector, depth + 1, line=line)
    elif isinstance(value, list):
        for item in value:
            _walk_allowlisted(item, key_path, collector, depth + 1, line=line)


def _extract_tsconfig(data: Any, collector: _RefCollector) -> None:
    if not isinstance(data, dict):
        return
    extends = data.get("extends")
    if isinstance(extends, str):
        collector.add("extends", extends, kind="config-reference")
    elif isinstance(extends, list):
        for item in extends:
            if isinstance(item, str):
                collector.add("extends", item, kind="config-reference")
    files = data.get("files")
    if isinstance(files, list):
        for item in files:
            collector.add("files", item, kind="config-reference")
    refs = data.get("references")
    if isinstance(refs, list):
        for ref in refs:
            if isinstance(ref, dict) and isinstance(ref.get("path"), str):
                raw_path = ref["path"].strip()
                if raw_path.endswith(".json"):
                    collector.add("references.path", raw_path, kind="config-reference")
                elif raw_path:
                    collector.add(
                        "references.path",
                        raw_path,
                        kind="config-reference",
                        suffix_if_dir="tsconfig.json",
                    )


def _extract_package_json_exports(value: Any, collector: _RefCollector, depth: int) -> None:
    if depth > MAX_CONFIG_DEPTH or len(collector.edges) >= MAX_CONFIG_REFS_PER_FILE:
        return
    if isinstance(value, str):
        collector.add("exports", value, kind="config-reference", require_relative_dot=True)
    elif isinstance(value, dict):
        for child in value.values():
            _extract_package_json_exports(child, collector, depth + 1)
    elif isinstance(value, list):
        for child in value:
            _extract_package_json_exports(child, collector, depth + 1)


def _extract_package_json(data: Any, collector: _RefCollector) -> None:
    if not isinstance(data, dict):
        return
    for field in ("main", "module", "types", "typings"):
        val = data.get(field)
        if isinstance(val, str):
            collector.add(field, val, kind="config-reference")
    bin_field = data.get("bin")
    if isinstance(bin_field, str):
        collector.add("bin", bin_field, kind="config-reference")
    elif isinstance(bin_field, dict):
        for val in bin_field.values():
            collector.add("bin", val, kind="config-reference")
    if "exports" in data:
        _extract_package_json_exports(data["exports"], collector, 0)


def _extract_pyproject(data: Any, collector: _RefCollector) -> None:
    if not isinstance(data, dict):
        return
    project = data.get("project")
    if isinstance(project, dict):
        readme = project.get("readme")
        if isinstance(readme, str):
            collector.add("project.readme", readme, kind="config-reference")
        elif isinstance(readme, dict) and isinstance(readme.get("file"), str):
            collector.add("project.readme.file", readme["file"], kind="config-reference")
        lic = project.get("license")
        if isinstance(lic, dict) and isinstance(lic.get("file"), str):
            collector.add("project.license.file", lic["file"], kind="config-reference")
    tool = data.get("tool")
    if isinstance(tool, dict):
        setuptools = tool.get("setuptools")
        if isinstance(setuptools, dict):
            dynamic = setuptools.get("dynamic")
            if isinstance(dynamic, dict):
                for section, spec in dynamic.items():
                    if isinstance(spec, dict):
                        files = spec.get("file")
                        if isinstance(files, str):
                            collector.add(
                                f"tool.setuptools.dynamic.{section}.file",
                                files,
                                kind="config-reference",
                            )
                        elif isinstance(files, list):
                            for item in files:
                                collector.add(
                                    f"tool.setuptools.dynamic.{section}.file",
                                    item,
                                    kind="config-reference",
                                )


def _extract_cargo(data: Any, collector: _RefCollector) -> None:
    if not isinstance(data, dict):
        return
    package = data.get("package")
    if isinstance(package, dict) and isinstance(package.get("build"), str):
        collector.add("package.build", package["build"], kind="config-reference")
    if isinstance(data.get("build"), str):
        collector.add("build", data["build"], kind="config-reference")
    lib = data.get("lib")
    if isinstance(lib, dict) and isinstance(lib.get("path"), str):
        collector.add("lib.path", lib["path"], kind="config-reference")
    bins = data.get("bin")
    if isinstance(bins, list):
        for entry in bins:
            if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                collector.add("bin.path", entry["path"], kind="config-reference")
    workspace = data.get("workspace")
    if isinstance(workspace, dict) and isinstance(workspace.get("members"), list):
        for member in workspace["members"]:
            collector.add(
                "workspace.members",
                member,
                kind="config-reference",
                suffix_if_dir="Cargo.toml",
            )


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for index, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_double and ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (index == 0 or line[index - 1].isspace()):
            return line[:index]
    return line


def _unquote_yaml_scalar(token: str) -> str:
    text = token.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        inner = text[1:-1]
        if "\\" in inner:
            # Leave escaped sequences unexpanded except standard \\ and \"
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    return text


def _is_quoted_token(token: str) -> bool:
    stripped = token.strip()
    return (
        len(stripped) >= 2
        and ((stripped[0] == '"' and stripped[-1] == '"') or (stripped[0] == "'" and stripped[-1] == "'"))
    )


def _unsafe_yaml_construct(token: str) -> str | None:
    stripped = token.strip()
    if not stripped or _is_quoted_token(stripped):
        return None
    if stripped.startswith("!"):
        return stripped.split()[0]
    if stripped.startswith("&") and len(stripped) > 1:
        return stripped.split()[0]
    if stripped.startswith("*") and len(stripped) > 1:
        return stripped.split()[0]
    return None


def _parse_yaml_flow_list(text: str) -> list[str] | None:
    stripped = text.strip()
    if not (stripped.startswith("[") and stripped.endswith("]")):
        return None
    inner = stripped[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    current: list[str] = []
    in_single = False
    in_double = False
    for ch in inner:
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "," and not in_single and not in_double:
            items.append("".join(current).strip())
            current = []
            continue
        current.append(ch)
    items.append("".join(current).strip())
    return items


def _parse_yaml_subset(
    source: str,
    relative_path: str,
) -> tuple[list[tuple[int, str, str]], str | None]:
    """Parse key-path / scalar entries from a safe YAML subset.

    Returns ([(lineno, key_path, value)], unsupported_construct).
    """
    lines = source.splitlines()
    if len(lines) > MAX_YAML_LINES:
        return [], "max-yaml-lines-exceeded"

    # Stack frames: (indent, key_name) where key_name == "-" marks sequence container
    stack: list[tuple[int, str]] = []
    entries: list[tuple[int, str, str]] = []
    block_indent: int | None = None

    for lineno, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if "\t" in raw_line[:indent]:
            return [], "tab-indentation"

        if block_indent is not None:
            if indent > block_indent:
                continue
            block_indent = None

        cleaned = _strip_yaml_comment(raw_line).rstrip()
        if not cleaned.strip():
            continue
        stripped = cleaned.strip()
        if stripped in {"---", "..."}:
            continue

        is_seq_line = stripped.startswith("- ") or stripped == "-"
        while stack and (stack[-1][0] > indent or (stack[-1][0] == indent and not is_seq_line)):
            stack.pop()

        # Sequence item
        if is_seq_line:
            if len(stack) >= MAX_CONFIG_DEPTH:
                return [], "max-yaml-depth-exceeded"
            rest = stripped[2:].strip() if stripped.startswith("- ") else ""
            colon_sep = re.search(r":(?:\s|$)", rest) if rest and not _is_quoted_token(rest) else None
            if colon_sep is not None:
                # "- key: val" compact mapping inside sequence
                key_part = rest[: colon_sep.start()]
                val_part = rest[colon_sep.start() + 1 :]
                key = _unquote_yaml_scalar(key_part)
                if key == "<<":
                    return [], "merge-key"
                unsafe = _unsafe_yaml_construct(key_part) or _unsafe_yaml_construct(val_part)
                if unsafe:
                    return [], unsafe
                item_indent = indent + 2
                stack.append((item_indent, key))
                key_path = ".".join(part for _, part in stack if part != "-")
                val_trimmed = val_part.strip()
                if val_trimmed in {"|", "|-", "|+", ">", ">-", ">+"}:
                    block_indent = indent
                elif val_trimmed:
                    flow = _parse_yaml_flow_list(val_trimmed)
                    if flow is not None:
                        for elem in flow:
                            elem_unsafe = _unsafe_yaml_construct(elem)
                            if elem_unsafe:
                                return [], elem_unsafe
                            entries.append((lineno, key_path, _unquote_yaml_scalar(elem)))
                    else:
                        entries.append((lineno, key_path, _unquote_yaml_scalar(val_trimmed)))
                continue

            unsafe = _unsafe_yaml_construct(rest)
            if unsafe:
                return [], unsafe
            key_path = ".".join(part for _, part in stack if part != "-")
            if rest:
                entries.append((lineno, key_path, _unquote_yaml_scalar(rest)))
            continue

        colon_sep = re.search(r":(?:\s|$)", stripped)
        if colon_sep is None:
            continue

        key_part = stripped[: colon_sep.start()]
        val_part = stripped[colon_sep.start() + 1 :]
        if not key_part.strip():
            continue
        key = _unquote_yaml_scalar(key_part)
        if key == "<<":
            return [], "merge-key"
        unsafe = _unsafe_yaml_construct(key_part) or _unsafe_yaml_construct(val_part)
        if unsafe:
            return [], unsafe

        if len(stack) >= MAX_CONFIG_DEPTH:
            return [], "max-yaml-depth-exceeded"
        stack.append((indent, key))
        key_path = ".".join(part for _, part in stack if part != "-")
        val_trimmed = val_part.strip()
        if not val_trimmed:
            continue
        if val_trimmed in {"|", "|-", "|+", ">", ">-", ">+"} or val_trimmed.startswith(("| ", "> ")):
            block_indent = indent
            continue
        flow = _parse_yaml_flow_list(val_trimmed)
        if flow is not None:
            for elem in flow:
                elem_unsafe = _unsafe_yaml_construct(elem)
                if elem_unsafe:
                    return [], elem_unsafe
                entries.append((lineno, key_path, _unquote_yaml_scalar(elem)))
        else:
            entries.append((lineno, key_path, _unquote_yaml_scalar(val_trimmed)))

    return entries, None


def _parse_yaml_file(path_str: str, source: str, result: ParseResult) -> None:
    entries, unsupported = _parse_yaml_subset(source, path_str)
    if unsupported is not None:
        result.parse_error = f"Unsupported YAML construct: {unsupported}"
        result.edges.append(
            EdgeCandidate(
                kind="config-limitation",
                source_symbol=None,
                target=path_str,
                line=None,
                confidence=0.0,
                evidence=f"yaml:unsupported->{unsupported}",
            )
        )
        result.summary = f"{CONFIG_REVISION} yaml (unsupported construct)"
        return

    collector = _RefCollector("yaml")
    name = PurePosixPath(path_str).name.lower()
    lower_path = path_str.lower()
    is_compose = (
        name.startswith("docker-compose.") or name.startswith("compose.")
    ) and name.endswith((".yml", ".yaml"))
    is_workflow = "/.github/workflows/" in f"/{lower_path}"

    for lineno, key_path, value in entries:
        leaf = key_path.rsplit(".", 1)[-1] if key_path else ""
        if leaf in EXPLICIT_FILE_REFERENCE_KEYS:
            collector.add(key_path, value, line=lineno, allow_fragment=leaf in {"$ref", "$schema"})
            continue
        if is_compose:
            parts = key_path.split(".")
            if len(parts) >= 3 and parts[0] == "services":
                tail = parts[2:]
                if tail == ["build", "dockerfile"] or tail == ["extends", "file"] or tail == ["env_file"]:
                    collector.add(key_path, value, line=lineno, kind="config-reference")
                    continue
            if parts[0] == "include" and leaf in {"include", "path"}:
                collector.add(key_path, value, line=lineno, kind="config-reference")
                continue
        if is_workflow and leaf == "uses" and value.strip().startswith("./"):
            collector.add(key_path, value, line=lineno, kind="config-reference", require_relative_dot=True)

    result.edges.extend(collector.edges)
    result.summary = (
        f"{CONFIG_REVISION} yaml ({len(collector.edges)} refs)"
        if collector.edges
        else "configuration"
    )


def _xml_local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_xml_file(path_str: str, source: str, result: ParseResult) -> None:
    match = _XML_UNSAFE_DECL_RE.search(source)
    if match:
        result.parse_error = "Unsupported XML DTD or entity declaration"
        result.edges.append(
            EdgeCandidate(
                kind="config-limitation",
                source_symbol=None,
                target=path_str,
                line=source.count("\n", 0, match.start()) + 1,
                confidence=0.0,
                evidence="xml:unsupported->dtd-or-entity",
            )
        )
        result.summary = f"{CONFIG_REVISION} xml (DTD/entity rejected)"
        return

    try:
        root = ET.fromstring(source)
    except ET.ParseError as exc:
        result.parse_error = f"XMLParseError: {exc}"
        result.summary = f"{CONFIG_REVISION} xml (parse error)"
        return

    collector = _RefCollector("xml")
    is_pom = PurePosixPath(path_str).name.lower() == "pom.xml"
    element_count = 0
    stack: list[tuple[ET.Element, int, tuple[str, ...]]] = [(root, 0, ())]

    while stack:
        elem, depth, parents = stack.pop()
        element_count += 1
        if element_count > MAX_XML_ELEMENTS or depth > MAX_CONFIG_DEPTH:
            result.edges.append(
                EdgeCandidate(
                    kind="config-limitation",
                    source_symbol=None,
                    target=path_str,
                    line=None,
                    confidence=0.0,
                    evidence="xml:budget-exceeded",
                )
            )
            break

        local_tag = _xml_local_name(elem.tag)
        path_parts = (*parents, local_tag)
        attr_no_ns = elem.attrib.get(f"{{{_XSI_NS}}}noNamespaceSchemaLocation")
        if attr_no_ns:
            collector.add("xsi:noNamespaceSchemaLocation", attr_no_ns, kind="config-schema")

        attr_schema_loc = elem.attrib.get(f"{{{_XSI_NS}}}schemaLocation")
        if attr_schema_loc:
            tokens = attr_schema_loc.split()
            for token in tokens:
                collector.add("xsi:schemaLocation", token, kind="config-schema")

        if elem.tag == f"{{{_XI_NS}}}include" or local_tag in {"include", "import"}:
            href = elem.attrib.get("href") or elem.attrib.get("schemaLocation")
            if href:
                attr_name = "href" if "href" in elem.attrib else "schemaLocation"
                edge_kind = "config-schema" if attr_name == "schemaLocation" else "config-reference"
                collector.add(f"{local_tag}.@{attr_name}", href, kind=edge_kind)

        for attr_key, attr_val in elem.attrib.items():
            attr_name = _xml_local_name(attr_key)
            if attr_name in EXPLICIT_FILE_REFERENCE_KEYS:
                collector.add(f"{local_tag}.@{attr_name}", attr_val)

        if is_pom and elem.text and elem.text.strip():
            if len(path_parts) >= 3 and path_parts[-2:] == ("parent", "relativePath"):
                collector.add("project.parent.relativePath", elem.text, kind="config-reference")
            elif len(path_parts) >= 3 and path_parts[-2:] == ("modules", "module"):
                collector.add(
                    "project.modules.module",
                    elem.text,
                    kind="config-reference",
                    suffix_if_dir="pom.xml",
                )

        if elem.text and elem.text.strip() and local_tag in EXPLICIT_FILE_REFERENCE_KEYS:
            collector.add(".".join(path_parts), elem.text)

        for child in reversed(list(elem)):
            stack.append((child, depth + 1, path_parts))

    result.edges.extend(collector.edges)
    result.summary = (
        f"{CONFIG_REVISION} xml ({len(collector.edges)} refs)"
        if result.edges
        else "configuration"
    )


class ConfigParser:
    languages = frozenset({"configuration"})

    def parse(self, path: Path, relative_path: str, source: str) -> ParseResult:
        result = ParseResult()
        if source.startswith("\ufeff"):
            source = source[1:]
        norm_rel = relative_path.replace("\\", "/")
        suffix = PurePosixPath(norm_rel).suffix.lower()

        if len(source) > MAX_CONFIG_SOURCE_CHARS:
            result.parse_error = f"Configuration file exceeds {MAX_CONFIG_SOURCE_CHARS} bytes"
            result.edges.append(
                EdgeCandidate(
                    kind="config-limitation",
                    source_symbol=None,
                    target=norm_rel,
                    line=None,
                    confidence=0.0,
                    evidence="config:source-budget-exceeded",
                )
            )
            result.summary = f"{CONFIG_REVISION} {suffix.lstrip('.')} (budget exceeded)"
            return result

        if suffix == ".json":
            try:
                data = json.loads(source)
            except (json.JSONDecodeError, RecursionError, ValueError) as exc:
                result.parse_error = f"{type(exc).__name__}: {exc}"
                result.summary = f"{CONFIG_REVISION} json (parse error)"
                return result
            collector = _RefCollector("json")
            name = PurePosixPath(norm_rel).name.lower()
            if name.startswith(("tsconfig", "jsconfig")) and name.endswith(".json"):
                _extract_tsconfig(data, collector)
            elif name == "package.json":
                _extract_package_json(data, collector)
            _walk_allowlisted(data, "", collector, 0)
            result.edges.extend(collector.edges)
            result.summary = (
                f"{CONFIG_REVISION} json ({len(collector.edges)} refs)"
                if collector.edges
                else "configuration"
            )
            return result

        if suffix == ".jsonl":
            collector = _RefCollector("jsonl")
            malformed = 0
            lines = source.splitlines()
            if len(lines) > MAX_JSONL_LINES:
                result.edges.append(
                    EdgeCandidate(
                        kind="config-limitation",
                        source_symbol=None,
                        target=norm_rel,
                        line=None,
                        confidence=0.0,
                        evidence="jsonl:max-lines-exceeded",
                    )
                )
            for lineno, raw_line in enumerate(lines[:MAX_JSONL_LINES], start=1):
                if not raw_line.strip():
                    continue
                try:
                    item = json.loads(raw_line)
                except (json.JSONDecodeError, RecursionError, ValueError):
                    malformed += 1
                    continue
                _walk_allowlisted(item, "", collector, 0, line=lineno)
            if malformed and not collector.edges:
                result.parse_error = f"Malformed JSONL lines ({malformed})"
            result.edges.extend(collector.edges)
            result.summary = (
                f"{CONFIG_REVISION} jsonl ({len(collector.edges)} refs)"
                if collector.edges
                else "configuration"
            )
            return result

        if suffix == ".toml":
            try:
                data = tomllib.loads(source)
            except (tomllib.TOMLDecodeError, ValueError, RecursionError) as exc:
                result.parse_error = f"{type(exc).__name__}: {exc}"
                result.summary = f"{CONFIG_REVISION} toml (parse error)"
                return result
            collector = _RefCollector("toml")
            name = PurePosixPath(norm_rel).name.lower()
            if name == "pyproject.toml":
                _extract_pyproject(data, collector)
            elif name == "cargo.toml":
                _extract_cargo(data, collector)
            _walk_allowlisted(data, "", collector, 0)
            result.edges.extend(collector.edges)
            result.summary = (
                f"{CONFIG_REVISION} toml ({len(collector.edges)} refs)"
                if collector.edges
                else "configuration"
            )
            return result

        if suffix in {".yaml", ".yml"}:
            _parse_yaml_file(norm_rel, source, result)
            return result

        if suffix == ".xml":
            _parse_xml_file(norm_rel, source, result)
            return result

        result.summary = f"{CONFIG_REVISION} unsupported"
        return result


__all__ = [
    "CONFIG_INTELLIGENCE_EXTENSIONS",
    "CONFIG_REVISION",
    "ConfigParser",
    "EXPLICIT_FILE_REFERENCE_KEYS",
    "MAX_CONFIG_DEPTH",
    "MAX_CONFIG_REFS_PER_FILE",
    "MAX_CONFIG_SOURCE_CHARS",
    "is_config_intelligence_path",
    "sanitize_config_target",
]
