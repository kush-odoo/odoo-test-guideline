#!/usr/bin/env python3
"""Check changed Odoo test files for common rule violations.

Read-only: inspects git diff (or --files) without running Odoo.

  check_changed_tests.py --repo ~/Workspace/enterprise
  check_changed_tests.py --repo ~/Workspace/odoo --base origin/master
  check_changed_tests.py --files addons/crm/static/tests/crm_rainbowman.test.js
"""
import argparse
import ast
import pathlib
import re
import subprocess
import sys

TEST_FILE_RX = re.compile(r"(?:^|/)(?:tests/.+\.py|static/tests/.+\.js)$")
TOUR_FILE_RX = re.compile(r"(?:^|/)static/tests/tours/.+\.js$")
HOOT_START_RX = re.compile(r"^[ \t]*test\b(?=[.(])", re.M)
HOOT_NAME_RX = re.compile(r"""\(\s*(["'`])(.+?)\1\s*,""", re.S)
DEVICE_RX = re.compile(r"""["'`](desktop|mobile|headless)["'`]""")
DESCRIBE_TAGS_RX = re.compile(r"^[ \t]*describe\.tags\(([^)]*)\)", re.M)
DESCRIBE_CURRENT_RX = re.compile(r"describe\.current\.tags\(([^)]*)\)")
ASSERT_RX = re.compile(
    r"assert|fail\(|start_\w*tour|browser_js|self\._?(?:check|test|verify|run|validate)|with self\."
)
HTTP_USE_RX = re.compile(r"\b(?:url_open|make_jsonrpc_request|start_\w*tour|browser_js|authenticate|opener)\b")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=False)


def changed_files(repo, base):
    if base:
        res = git(repo, "diff", "--name-status", f"{base}...HEAD")
        if res.returncode:
            sys.exit(res.stderr.strip() or f"git diff failed in {repo}")
        out = []
        for line in res.stdout.splitlines():
            parts = line.split("\t")
            status, path = parts[0][0], parts[-1]
            if status != "D" and TEST_FILE_RX.search(path):
                out.append((status, path))
        return out

    # Unstaged + staged + untracked
    res = git(repo, "status", "--porcelain")
    if res.returncode:
        sys.exit(res.stderr.strip() or f"git status failed in {repo}")
    out = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        code = line[:2]
        path = line[3:].split(" -> ")[-1]
        if "D" in code:
            continue
        if TEST_FILE_RX.search(path):
            status = "A" if "?" in code or "A" in code else "M"
            out.append((status, path))
    return out


def check_python(path, source, branch):
    findings = []
    try:
        tree = ast.parse(source)
    except SyntaxError as err:
        return [f"{path}: syntax error: {err}"]

    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        bases = [ast.unparse(b) for b in node.bases]
        cls_src = ast.get_source_segment(source, node) or ""
        if any("HttpCase" in b for b in bases) and not HTTP_USE_RX.search(cls_src):
            findings.append(
                f"{path}:{node.lineno} {node.name}: inherits HttpCase without url_open/make_jsonrpc_request/tour"
            )
        if branch == "master" and any("at_install" in ast.unparse(d) for d in node.decorator_list):
            findings.append(
                f"{path}:{node.lineno} {node.name}: explicit at_install on master (master defaults to post_install)"
            )

        for item in node.body:
            if not (isinstance(item, ast.FunctionDef) and item.name.startswith("test")):
                continue
            body = item.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                body = body[1:]
            decorators = [ast.unparse(d) for d in item.decorator_list]
            first = ast.unparse(body[0]) if body else ""
            if first.startswith("self.skipTest(") or any(re.match(r"(unittest\.)?skip\(", d) for d in decorators):
                findings.append(f"{path}:{item.lineno} {node.name}.{item.name}: unconditional skip")
                continue
            seg = ast.get_source_segment(source, item) or ""
            if not ASSERT_RX.search(seg.split("\n", 1)[-1]):
                findings.append(
                    f"{path}:{item.lineno} {node.name}.{item.name}: no visible assertion (verify or document no-crash intent)"
                )
    return findings


def _active_describe_tag_spans(source):
    """Find (start, end) character spans covered by top-level `describe.tags(...)`."""
    spans = []
    # `describe.tags("desktop");` applies to subsequent sibling `describe(...)` or `test(...)` in same block
    # or `describe.tags("desktop")("title", () => { ... })`
    for m in DESCRIBE_TAGS_RX.finditer(source):
        if DEVICE_RX.search(m.group(1)):
            # Covers from this statement to end of its enclosing block (or EOF if top-level)
            depth = 0
            for ch in source[: m.start()]:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth = max(0, depth - 1)
            end = len(source)
            if depth > 0:
                cur = depth
                for idx in range(m.end(), len(source)):
                    if source[idx] == "{":
                        cur += 1
                    elif source[idx] == "}":
                        cur -= 1
                        if cur < depth:
                            end = idx
                            break
            spans.append((m.start(), end))
    return spans


def check_hoot(path, source):
    file_tags = DESCRIBE_CURRENT_RX.search(source)
    if file_tags and DEVICE_RX.search(file_tags.group(1)):
        return []
    desc_spans = _active_describe_tag_spans(source)
    starts = [m.start() for m in HOOT_START_RX.finditer(source)]
    pending = ""
    bare = []
    for start, end in zip(starts, [*starts[1:], len(source)]):
        text = source[start:end]
        name = HOOT_NAME_RX.search(text)
        head = text[: name.start()] if name else text
        if re.match(r"\s*test\.tags\([^)]*\)\s*;?\s*$", text) or not name:
            pending += text
            continue
        in_desc_tag = any(s <= start <= e for s, e in desc_spans)
        if not in_desc_tag and not DEVICE_RX.search(pending + head):
            line = source.count("\n", 0, start) + 1
            bare.append((line, name.group(2)))
        pending = ""

    if not bare:
        return []
    note = " (reads isSmall: check before tagging)" if "isSmall" in source else ""
    sample = ", ".join(f":{ln} {nm!r}" for ln, nm in bare[:3])
    more = f" (+{len(bare) - 3} more)" if len(bare) > 3 else ""
    return [f"{path}: {len(bare)} HOOT test(s) missing desktop/mobile/headless tag{note}: {sample}{more}"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".", help="git repository path")
    parser.add_argument("--base", default="", help="base git ref to diff against (e.g. origin/master)")
    parser.add_argument("--files", nargs="*", default=[], help="explicit test file paths to check")
    parser.add_argument("--strict", action="store_true", help="exit 1 if any finding is reported")
    args = parser.parse_args()

    repo_path = pathlib.Path(args.repo).expanduser().resolve()
    branch = git(str(repo_path), "branch", "--show-current").stdout.strip()

    targets = [("M", f) for f in args.files] if args.files else changed_files(str(repo_path), args.base)
    if not targets:
        print("No changed test files to check.")
        return

    findings = []
    for status, rel in targets:
        full = pathlib.Path(rel) if pathlib.Path(rel).is_absolute() else repo_path / rel
        if not full.exists():
            continue
        if status == "A" and TOUR_FILE_RX.search(rel):
            findings.append(f"{rel}: new tour added — verify Python + HOOT cannot catch this bug")
            continue
        src = full.read_text(errors="replace")
        if rel.endswith(".py"):
            findings.extend(check_python(rel, src, branch))
        elif rel.endswith(".test.js") and "17.0" not in branch:
            findings.extend(check_hoot(rel, src))

    if not findings:
        print(f"OK: {len(targets)} test file(s) checked, no rule issues found.")
        return

    print(f"Found {len(findings)} test-rule issue(s) across {len(targets)} file(s):")
    for item in findings:
        print(f"- {item}")
    if args.strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
