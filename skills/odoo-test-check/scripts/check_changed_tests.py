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
DESCRIBE_CALL_RX = re.compile(r"^[ \t]*describe\s*\(", re.M)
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


def post_install_default(branch):
    """True on master and saas-19.1+, where tests default to post_install."""
    match = re.match(r"(?:(master)|saas-(\d+)\.(\d+)|(\d+)\.0)(?:-|$)", branch)
    if not match:
        return False
    if match.group(1):
        return True
    if match.group(2):
        return (int(match.group(2)), int(match.group(3))) >= (19, 1)
    return int(match.group(4)) >= 20


def before_hoot(branch):
    """True on 17.0 and older and on saas-17.1, which have no HOOT."""
    match = re.match(r"(?:saas-(\d+)\.(\d+)|(\d+)\.0)(?:-|$)", branch)
    if not match:
        return False
    if match.group(1):
        return (int(match.group(1)), int(match.group(2))) < (17, 2)
    return int(match.group(3)) <= 17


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
        if post_install_default(branch) and any(re.search(r"[\"']at_install[\"']", ast.unparse(d)) for d in node.decorator_list):
            findings.append(
                f"{path}:{node.lineno} {node.name}: note: explicit at_install where post_install is the default (master, saas-19.1+);"
                " keep it only if the test needs install-time state"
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


def _close(source, open_idx):
    """Index of the brace closing the one at open_idx (strings are not parsed)."""
    depth = 0
    for idx in range(open_idx, len(source)):
        if source[idx] == "{":
            depth += 1
        elif source[idx] == "}":
            depth -= 1
            if not depth:
                return idx
    return len(source)


def device_tagged_spans(source):
    """Spans of source whose HOOT tests get a device tag from a suite.

    `describe.current.tags(...)` tags the suite it is written in (the file at top
    level); `describe.tags(...);` tags only the next `describe(...)` block.
    """
    spans = []
    for match in DESCRIBE_CURRENT_RX.finditer(source):
        if not DEVICE_RX.search(match.group(1)):
            continue
        depth, start = 0, None
        for idx in range(match.start() - 1, -1, -1):
            if source[idx] == "}":
                depth += 1
            elif source[idx] == "{":
                if not depth:
                    start = idx
                    break
                depth -= 1
        spans.append((0, len(source)) if start is None else (start, _close(source, start)))
    for match in DESCRIBE_TAGS_RX.finditer(source):
        if not DEVICE_RX.search(match.group(1)):
            continue
        block = DESCRIBE_CALL_RX.search(source, match.end())
        brace = source.find("{", block.end()) if block else -1
        if brace >= 0:
            spans.append((block.start(), _close(source, brace)))
    return spans


def check_hoot(path, source):
    desc_spans = device_tagged_spans(source)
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

    if args.files:
        targets = [
            ("M" if not git(str(repo_path), "ls-files", "--error-unmatch", "--", f).returncode else "A", f)
            for f in args.files
        ]
    else:
        targets = changed_files(str(repo_path), args.base)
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
        elif rel.endswith(".test.js") and not before_hoot(branch):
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
