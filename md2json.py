#!/usr/bin/env python3
"""Convert between Markdown and JSON (markdown-it-py AST) in both directions.

Usage:
    python md2json.py input.md  [output.json]   # Markdown -> JSON
    python md2json.py input.json [output.md]    # JSON -> Markdown

Direction is auto-detected from the input extension. Force it with
--to-json / --to-md if needed.

If the output path is omitted, the result is printed on stdout.

Dependencies:
    pip install markdown-it-py mdformat
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from markdown_it import MarkdownIt
    from markdown_it.token import Token
except ImportError:
    sys.stderr.write(
        "Missing dependency: markdown-it-py.\n"
        "Install it with:\n    pip install markdown-it-py mdformat\n"
    )
    sys.exit(2)


# ----- Markdown -> JSON ---------------------------------------------------

def token_to_dict(token: Token) -> dict:
    data = {
        "type": token.type,
        "tag": token.tag,
        "nesting": token.nesting,
        "level": token.level,
        "block": token.block,
        "hidden": token.hidden,
        "markup": token.markup,
        "info": token.info,
        "content": token.content,
        "meta": token.meta,
        "map": token.map,
        "attrs": dict(token.attrs) if token.attrs else None,
    }
    if token.children:
        data["children"] = [token_to_dict(c) for c in token.children]
    return data


def _parser() -> MarkdownIt:
    return MarkdownIt("commonmark", {"html": True}).enable("table").enable("strikethrough")


def markdown_to_ast(text: str) -> list[dict]:
    return [token_to_dict(t) for t in _parser().parse(text)]


# ----- JSON -> Markdown ---------------------------------------------------

def dict_to_token(d: dict) -> Token:
    t = Token(type=d["type"], tag=d.get("tag", ""), nesting=d.get("nesting", 0))
    t.level = d.get("level", 0)
    t.block = d.get("block", False)
    t.hidden = d.get("hidden", False)
    t.markup = d.get("markup", "") or ""
    t.info = d.get("info", "") or ""
    t.content = d.get("content", "") or ""
    t.meta = d.get("meta") or {}
    t.map = d.get("map")
    if d.get("attrs"):
        t.attrs = dict(d["attrs"])
    children = d.get("children")
    if children:
        t.children = [dict_to_token(c) for c in children]
    return t


def ast_to_markdown(ast: list[dict]) -> str:
    try:
        from mdformat.renderer import MDRenderer
    except ImportError:
        sys.stderr.write(
            "Missing dependency for JSON -> Markdown: mdformat.\n"
            "Install it with:\n    pip install mdformat\n"
        )
        sys.exit(2)
    tokens = [dict_to_token(d) for d in ast]
    return MDRenderer().render(tokens, options={"parser_extension": []}, env={})


# ----- CLI ----------------------------------------------------------------

def _detect_direction(input_path: Path, forced: str | None) -> str:
    if forced:
        return forced
    suffix = input_path.suffix.lower()
    if suffix in {".md", ".markdown"}:
        return "to-json"
    if suffix == ".json":
        return "to-md"
    sys.stderr.write(
        f"Cannot infer direction from extension '{suffix}'. "
        "Pass --to-json or --to-md.\n"
    )
    sys.exit(1)


def _default_output(input_path: Path, direction: str) -> Path | None:
    return None  # stdout by default


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert between Markdown and JSON (markdown-it-py AST)."
    )
    parser.add_argument("input", type=Path, help="Path to the input file.")
    parser.add_argument(
        "output", type=Path, nargs="?", help="Optional output path. Defaults to stdout."
    )
    direction = parser.add_mutually_exclusive_group()
    direction.add_argument("--to-json", action="store_true", help="Force Markdown -> JSON.")
    direction.add_argument("--to-md", action="store_true", help="Force JSON -> Markdown.")
    parser.add_argument(
        "--indent", type=int, default=2,
        help="JSON indentation (default: 2). Use 0 for compact output.",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        sys.stderr.write(f"Error: input file not found: {args.input}\n")
        return 1

    forced = "to-json" if args.to_json else "to-md" if args.to_md else None
    direction = _detect_direction(args.input, forced)

    text = args.input.read_text(encoding="utf-8")

    if direction == "to-json":
        ast = markdown_to_ast(text)
        indent = args.indent if args.indent > 0 else None
        payload = json.dumps(ast, ensure_ascii=False, indent=indent)
        trailing_nl = indent is not None
    else:
        try:
            ast = json.loads(text)
        except json.JSONDecodeError as exc:
            sys.stderr.write(f"Invalid JSON: {exc}\n")
            return 1
        if not isinstance(ast, list):
            sys.stderr.write("Expected a JSON list of tokens at the top level.\n")
            return 1
        payload = ast_to_markdown(ast)
        trailing_nl = not payload.endswith("\n")

    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass
        sys.stdout.write(payload)
        if trailing_nl:
            sys.stdout.write("\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
