#!/usr/bin/env python3
"""Check dashboard translation coverage and placeholder consistency.

The dashboard uses English source strings as translation keys (see
``app/i18n.py``).  This script statically scans the ``app/`` package for
literal ``t("...")`` calls and verifies that

1. every literal has an entry in ``app/locales/zh/*.json`` (or a page-level
   catalogue), and
2. the ``str.format`` placeholders of the source string and its translation
   match (same names/specs — order may differ).

It also reports catalogue entries that are no longer referenced anywhere
(informational only: shared strings may be looked up through non-literal
arguments, so unused entries are not treated as errors).

Usage::

    python scripts/check_i18n.py            # human-readable report
    python scripts/check_i18n.py --strict   # non-zero exit on any problem
"""

from __future__ import annotations

import argparse
import ast
import json
import string
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = REPO_ROOT / "app"
LOCALES = APP_ROOT / "locales"
LANGUAGES = ("zh",)

#: Strings that are intentionally not translated (debug/CLI-only or empty).
IGNORED = {"", "…"}


def load_catalogue(language: str) -> dict[str, str]:
    catalogue, _ = load_catalogue_with_sources(language)
    return catalogue


#: Catalogue keys whose values disagreed across files (populated on load).
CONFLICTS: list[tuple[str, str, str, str, str]] = []


def load_catalogue_with_sources(
    language: str,
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the merged catalogue and the ``key -> source file`` map."""
    catalogue: dict[str, str] = {}
    sources: dict[str, str] = {}
    root = LOCALES / language
    if not root.is_dir():
        return catalogue, sources
    for path in sorted(root.rglob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            continue
        for key, value in data.items():
            if not isinstance(value, str):
                continue
            if key in catalogue and catalogue[key] != value:
                previous = sources.get(key, "?")
                CONFLICTS.append(
                    (
                        str(key),
                        previous,
                        str(path.relative_to(REPO_ROOT)),
                        catalogue[key],
                        value,
                    )
                )
            catalogue[str(key)] = value
            sources[str(key)] = str(path.relative_to(REPO_ROOT))
    return catalogue, sources


def _t_literal_calls(tree: ast.AST) -> list[tuple[int, str]]:
    """Return ``(lineno, literal)`` for every ``t("...")``/``translate("...")``."""
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func
        name = None
        if isinstance(function, ast.Name):
            name = function.id
        elif isinstance(function, ast.Attribute):
            name = function.attr
        if name not in {"t", "translate"}:
            continue
        if not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            found.append((node.lineno, first.value))
    return found


def _placeholders(text: str) -> set[str]:
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError:
        return set()
    names: set[str] = set()
    for _, field_name, format_spec, conversion in parsed:
        if field_name is None:  # literal text chunk, not a replacement field
            continue
        names.add(f"{field_name}|{conversion or ''}|{format_spec}")
    return names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 on problems")
    parser.add_argument("--language", default="zh", choices=LANGUAGES)
    args = parser.parse_args()

    catalogue = load_catalogue(args.language)
    source_files = sorted(APP_ROOT.rglob("*.py"))
    referenced: set[str] = set()
    missing: list[tuple[str, int, str]] = []
    placeholder_problems: list[tuple[str, str, set[str], set[str]]] = []
    n_literals = 0

    for path in source_files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:  # pragma: no cover - defensive
            print(f"SYNTAX ERROR {path}: {exc}", file=sys.stderr)
            return 2
        for lineno, literal in _t_literal_calls(tree):
            if literal in IGNORED:
                continue
            n_literals += 1
            referenced.add(literal)
            translated = catalogue.get(literal)
            if translated is None:
                missing.append((str(path.relative_to(REPO_ROOT)), lineno, literal))
                continue
            source_ph = _placeholders(literal)
            target_ph = _placeholders(translated)
            if source_ph != target_ph:
                placeholder_problems.append(
                    (str(path.relative_to(REPO_ROOT)), literal, source_ph, target_ph)
                )

    print(
        f"Scanned {len(source_files)} Python files under app/: "
        f"{n_literals} literal t() strings."
    )
    print(f"Catalogue entries ({args.language}): {len(catalogue)}.")

    if missing:
        print(f"\nMISSING TRANSLATIONS ({len(missing)}):")
        for path, lineno, literal in missing:
            preview = literal.replace("\n", "\\n")[:110]
            print(f"  {path}:{lineno}: {preview!r}")
    if placeholder_problems:
        print(f"\nPLACEHOLDER MISMATCH ({len(placeholder_problems)}):")
        for path, literal, source_ph, target_ph in placeholder_problems:
            preview = literal.replace("\n", "\\n")[:80]
            print(f"  {path}: {preview!r}")
            print(f"    source: {sorted(source_ph)}")
            print(f"    target: {sorted(target_ph)}")

    unused = sorted(set(catalogue) - referenced)
    if unused:
        print(f"\nUnreferenced catalogue entries ({len(unused)}) — informational:")
        for entry in unused[:20]:
            preview = entry.replace("\n", "\\n")[:100]
            print(f"  {preview!r}")
        if len(unused) > 20:
            print(f"  … and {len(unused) - 20} more")

    if CONFLICTS:
        print(f"\nCATALOGUE CONFLICTS ({len(CONFLICTS)}) — same key, different translation:")
        for key, first, second, first_value, second_value in CONFLICTS:
            print(f"  {key!r}: {first}={first_value!r} vs {second}={second_value!r}")

    problems = len(missing) + len(placeholder_problems) + len(CONFLICTS)
    if problems:
        print(f"\nFAIL: {problems} problem(s).")
        return 1 if args.strict else 0
    print("\nOK: all literal dashboard strings are translated with matching placeholders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
