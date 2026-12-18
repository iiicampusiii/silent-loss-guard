#!/usr/bin/env python3
"""lossguard - report silent content loss in data that passes through a pipeline.

Zero dependencies: Python standard library only. No network calls, no API keys,
no token spend at runtime.

The tool does not fix the upstream code that lost the data. It makes the loss
visible, with a path, before the bad value reaches a user or a database.

Usage:
    python3 -m lossguard diff before.json after.json
    python3 -m lossguard scan payload.json
    python3 -m lossguard diff before.json after.json --json
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Any, Iterable, Optional

REPLACEMENT_CHAR = "\ufffd"
BLOCKING = ("loss", "damage")


@dataclass(frozen=True)
class Finding:
    """One detected loss or damage signal."""

    kind: str
    path: str
    detail: str
    severity: str  # "loss" | "damage" | "warning"

    def as_dict(self) -> dict:
        return {
            "kind": self.kind,
            "path": self.path,
            "detail": self.detail,
            "severity": self.severity,
        }


def repair_mojibake(text: str) -> Optional[str]:
    """Return the most likely original text if `text` looks like a wrong-charset decode.

    Tries the two single-byte mappings that commonly produce mojibake (latin-1 and
    cp1252), re-encodes them and decodes the result as UTF-8. Returns None when the
    string is already valid UTF-8 or the reinterpretation does not produce text.
    """
    if not isinstance(text, str) or not text:
        return None
    for encoding in ("latin-1", "cp1252"):
        try:
            raw = text.encode(encoding)
        except UnicodeEncodeError:
            continue
        try:
            candidate = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if candidate != text and REPLACEMENT_CHAR not in candidate:
            return candidate
    return None


def _path(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _index_path(path: str, index: int) -> str:
    return f"{path}[{index}]" if path else f"[{index}]"


def _short(value: Any, limit: int = 60) -> str:
    try:
        text = json.dumps(value, ensure_ascii=False, default=repr)
    except Exception:
        text = repr(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _item_key(item: Any) -> str:
    return json.dumps(item, sort_keys=True, ensure_ascii=False, default=repr)


def _multiset_difference(before: list, after: list) -> list:
    """Items present in `before` but not matched in `after` (order independent)."""
    remaining = [_item_key(item) for item in after]
    missing = []
    for item in before:
        key = _item_key(item)
        if key in remaining:
            remaining.remove(key)
        else:
            missing.append(item)
    return missing


def _scalar_change(before: Any, after: Any, path: str) -> Optional[Finding]:
    if before == after:
        return None
    if isinstance(before, bool) or isinstance(after, bool):
        return Finding("value_changed", path, f"{before!r} -> {after!r}", "loss")
    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return Finding("value_changed", path, f"{before!r} -> {after!r}", "loss")
    if isinstance(before, (int, float)) and isinstance(after, str):
        try:
            same_number = float(after) == float(before)
        except ValueError:
            same_number = False
        # A plain decimal string is a common JSON round-trip; a leading zero or a
        # non-numeric suffix means content was lost, so that is a loss.
        plain_integer = len(after) > 1 and after.lstrip("-").startswith("0")
        if same_number and not plain_integer:
            return Finding("type_changed", path, f"number {before!r} -> string {after!r}", "warning")
        return Finding("type_changed", path, f"number {before!r} -> string {after!r}", "loss")
    if isinstance(before, str) and isinstance(after, (int, float)):
        text = before.strip()
        plain_integer = len(text) > 1 and text.lstrip("-").startswith("0")
        try:
            same_number = float(text) == float(after)
        except ValueError:
            same_number = False
        if same_number and not plain_integer:
            return Finding("type_changed", path, f"string {before!r} -> number {after!r}", "warning")
        return Finding("type_changed", path, f"string {before!r} -> number {after!r}", "loss")
    if type(before) is not type(after):
        return Finding("type_changed", path, f"{type(before).__name__} -> {type(after).__name__}", "loss")
    return Finding("value_changed", path, f"{before!r} -> {after!r}", "loss")


def _string_findings(before: str, after: str, path: str) -> Iterable[Finding]:
    if REPLACEMENT_CHAR in after:
        yield Finding(
            "replacement_char",
            path,
            "output contains U+FFFD replacement characters (encoding damage)",
            "damage",
        )
    # Always test the text itself, not only the delta: `scan` has no baseline and a
    # damaged string can be identical on both sides of a comparison.
    repaired = repair_mojibake(after)
    if repaired is not None:
        yield Finding(
            "mojibake",
            path,
            f"string looks like a wrong-charset decode; likely original: {repaired[:60]!r}",
            "damage",
        )
    if after == before:
        return
    yield Finding("value_changed", path, f"{before!r} -> {after!r}", "loss")


def compare(before: Any, after: Any, path: str = "") -> list[Finding]:
    """Return every loss/damage/warning finding when `after` is compared to `before`."""
    findings: list[Finding] = []

    if isinstance(before, dict) and isinstance(after, dict):
        for key in before:
            child = _path(path, key)
            if key not in after:
                findings.append(
                    Finding("key_removed", child, f"key '{key}' is present in the input and missing in the output", "loss")
                )
            else:
                findings.extend(compare(before[key], after[key], child))
        for key in after:
            if key not in before:
                findings.append(
                    Finding("key_added", _path(path, key), f"key '{key}' appears only in the output", "warning")
                )
        # Keys are data too: a mangled or truncated key is a loss even when the
        # value underneath it looks unchanged.
        for key in list(before) + [k for k in after if k not in before]:
            findings.extend(_string_findings(key, key, _path(path, key)))
        return findings

    if isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            # Compare as multisets: a prepend or middle insert must not look like a
            # per-item loss just because the positions shifted.
            missing = _multiset_difference(before, after)
            if missing:
                findings.append(
                    Finding(
                        "list_shortened",
                        path or "$",
                        f"list length {len(before)} -> {len(after)}; {len(missing)} item(s) absent from the output "
                        f"(first missing: {_short(missing[0])})",
                        "loss",
                    )
                )
            else:
                findings.append(
                    Finding("list_grew", path or "$", f"list length {len(before)} -> {len(after)}", "warning")
                )
            return findings
        for index, (old, new) in enumerate(zip(before, after)):
            findings.extend(compare(old, new, _index_path(path, index)))
        return findings

    if isinstance(before, str) and isinstance(after, str):
        findings.extend(_string_findings(before, after, path or "$"))
        return findings

    if type(before) is not type(after) or before != after:
        finding = _scalar_change(before, after, path or "$")
        if finding is not None:
            findings.append(finding)
    return findings


def scan_damage(document: Any, path: str = "$") -> list[Finding]:
    """Flag encoding damage anywhere inside a single document (no baseline needed)."""
    findings: list[Finding] = []
    if isinstance(document, dict):
        for key, value in document.items():
            findings.extend(_string_findings(key, key, _path(path, key)))
            findings.extend(scan_damage(value, _path(path, key)))
    elif isinstance(document, list):
        for index, value in enumerate(document):
            findings.extend(scan_damage(value, _index_path(path, index)))
    elif isinstance(document, str):
        findings.extend(_string_findings(document, document, path))
    return findings


def load_json(path: str) -> Any:
    # utf-8-sig tolerates a BOM, which is common in files exported from Windows tools.
    with open(path, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def format_findings(findings: list[Finding]) -> str:
    if not findings:
        return "no loss or damage detected"
    lines = []
    for item in findings:
        lines.append(f"{item.severity.upper():7} {item.kind:18} {item.path}: {item.detail}")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lossguard",
        description="Report silent content loss in data that passes through a pipeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    diff_parser = subparsers.add_parser("diff", help="compare two JSON documents")
    diff_parser.add_argument("before", help="JSON file with the original data")
    diff_parser.add_argument("after", help="JSON file with the transformed data")
    diff_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    scan_parser = subparsers.add_parser("scan", help="check one JSON document for encoding damage")
    scan_parser.add_argument("payload", help="JSON file to inspect")
    scan_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    args = parser.parse_args(argv)

    try:
        if args.command == "diff":
            before = load_json(args.before)
            after = load_json(args.after)
            findings = compare(before, after)
        else:
            findings = scan_damage(load_json(args.payload))
    except (OSError, ValueError) as error:
        if args.json:
            print(json.dumps({"error": str(error)}, ensure_ascii=False))
        else:
            print(f"lossguard: cannot read input: {error}", file=sys.stderr)
        return 2
    except (RecursionError, OverflowError, MemoryError) as error:
        if args.json:
            print(json.dumps({"error": f"processing failed: {error}"}, ensure_ascii=False))
        else:
            print(f"lossguard: processing failed: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # last line of defence: never leak a traceback as a result
        if args.json:
            print(json.dumps({"error": f"processing failed: {error}"}, ensure_ascii=False))
        else:
            print(f"lossguard: processing failed: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps([item.as_dict() for item in findings], ensure_ascii=False, indent=2))
    else:
        print(format_findings(findings))

    blocking = [item for item in findings if item.severity in BLOCKING]
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
