#!/usr/bin/env python3
"""Find the existing Odoo tests closest to a behaviour, or list cleanup leads.

Reads a git ref of the local checkouts, so the checked-out branch does not matter.
Read-only: never runs a test.

  find_test_home.py [module ...] --terms word,other_word [--ref origin/master] [--limit 12]
  find_test_home.py module [...] --audit [--ref origin/master]

--terms  ranks files, then single tests, by how many of the words they contain. Give the
         method, field and domain words. Without a module it searches every module.
--audit  lists identical Python test bodies, unconditional skips, tests with no visible
         assertion and untagged HOOT tests. Leads to read, not verdicts.

Checkouts: $ODOO_ENTERPRISE and $ODOO_SRC, else ~/Workspace/ or ~/src/ {enterprise,odoo}.
"""
import argparse
import ast
import collections
import os
import pathlib
import re
import subprocess
import sys

TEST_PATH_RX = re.compile(r"(?:^|/)([^/]+)/(?:tests/.+\.py|static/tests/.+\.js)$")
HOOT_START_RX = re.compile(r"^[ \t]*test\b(?=[.(])", re.M)
HOOT_NAME_RX = re.compile(r"""\(\s*(["'`])(.+?)\1\s*,""", re.S)
DEVICE_RX = re.compile(r"""["'`](desktop|mobile|headless)["'`]""")
DESCRIBE_TAGS_RX = re.compile(r"^[ \t]*describe\.tags\(([^)]*)\)", re.M)
DESCRIBE_CURRENT_RX = re.compile(r"describe\.current\.tags\(([^)]*)\)")
DESCRIBE_CALL_RX = re.compile(r"^[ \t]*describe\s*\(", re.M)
ASSERT_RX = re.compile(r"assert|fail\(|start_\w*tour|browser_js|self\._?(?:check|test|verify|run|validate)|with self\.")


def checkouts():
    home = pathlib.Path.home()
    found = []
    for variable, name in (("ODOO_ENTERPRISE", "enterprise"), ("ODOO_SRC", "odoo")):
        candidates = [os.environ.get(variable), home / "Workspace" / name, home / "src" / name]
        path = next((p for p in candidates if p and (pathlib.Path(p) / ".git").exists()), None)
        if path:
            found.append(str(path))
    if not found:
        sys.exit("No checkout found: set ODOO_ENTERPRISE and ODOO_SRC.")
    return found


def git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", repo, *args], input=stdin, capture_output=True, check=False)


def read_tests(modules, ref, terms):
    """Yield (path, source) of the test files of `modules` (all if empty) holding any of `terms`."""
    seen_modules = set()
    for repo in checkouts():
        listing = git(repo, "ls-tree", "-r", "--name-only", ref)
        if listing.returncode:
            # A commit hash exists in one repository only: search the others.
            print(f"! {ref} not found in {repo}, skipped", file=sys.stderr)
            continue
        paths = []
        for path in listing.stdout.decode().splitlines():
            match = TEST_PATH_RX.search(path)
            if not match:
                continue
            # tests/common/x.py: the module is the folder that holds tests/ or static/
            module = re.split(r"/(?:static/)?tests/", path, maxsplit=1)[0].rsplit("/", 1)[-1]
            if not modules or module in modules:
                seen_modules.add(module)
                paths.append(path)
        if terms and paths:
            patterns = [arg for term in terms for arg in ("-e", term)]
            # A term can also sit in the path, so keep those files too.
            hits = git(repo, "grep", "-liF", *patterns, ref, "--", "*/tests/*")
            matching = {line.split(":", 1)[1] for line in hits.stdout.decode().splitlines()}
            paths = [p for p in paths if p in matching or any(t in p.lower() for t in terms)]
        request = "".join(f"{ref}:{path}\n" for path in paths).encode()
        blob = git(repo, "cat-file", "--batch", stdin=request).stdout
        position = 0
        for path in paths:
            header_end = blob.index(b"\n", position)
            size = int(blob[position:header_end].rsplit(b" ", 1)[-1])
            yield path, blob[header_end + 1:header_end + 1 + size].decode(errors="replace")
            position = header_end + 1 + size + 1
    for module in sorted(set(modules) - seen_modules):
        print(f"! no test files for module {module!r} at {ref}", file=sys.stderr)


def python_tests(path, source):
    """Yield (class name, bases, node, text) for each test method."""
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        print(f"! not parsed: {path}: {error}", file=sys.stderr)
        return
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        bases = ", ".join(ast.unparse(base) for base in cls.bases)
        for node in cls.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                yield cls.name, bases, node, ast.get_source_segment(source, node) or ""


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


def hoot_tests(source):
    """Yield (name, line, text, devices); text runs to the next test."""
    starts = [match.start() for match in HOOT_START_RX.finditer(source)]
    pending = ""  # `test.tags("desktop");` written on the line above the test it applies to
    for start, end in zip(starts, [*starts[1:], len(source)], strict=True):
        text = source[start:end]
        name = HOOT_NAME_RX.search(text)
        head = text[:name.start()] if name else text
        if re.match(r"\s*test\.tags\([^)]*\)\s*;?\s*$", text) or not name:
            pending += text
            continue
        line = source.count("\n", 0, start) + 1
        yield name.group(2), line, text, set(DEVICE_RX.findall(pending + head))
        pending = ""


def tests_of(path, source):
    """Yield (kind, label, text) for each test of a file."""
    if path.endswith(".py"):
        for cls, bases, node, text in python_tests(path, source):
            yield "python", f"{path}:{node.lineno} {cls}({bases}).{node.name}", text
    elif path.endswith(".test.js"):
        for name, line, text, _devices in hoot_tests(source):
            yield "hoot", f'{path}:{line} "{name}"', text
    elif "web_tour.tours" in source:
        yield "tour", path, source


def rank(modules, ref, terms, limit):
    files, tests = collections.Counter(), []
    for path, source in read_tests(modules, ref, terms):
        for kind, label, text in tests_of(path, source):
            haystack, name = f"{label}\n{text}".lower(), label.lower()
            hits = [term for term in terms if term in haystack]
            if not hits:
                continue
            files[path] += 1
            in_name = sum(term in name for term in hits)
            count = sum(haystack.count(term) for term in hits)
            tests.append((-len(hits), -in_name, -count, label, kind, hits))
    print(f"## Files with the most matching tests ({ref})")
    for path, count in files.most_common(max(limit // 2, 3)):
        print(f"{count:4}  {path}")
    print("\n## Closest single tests")
    for hit_count, _in_name, _count, label, kind, hits in sorted(tests)[:limit]:
        print(f"{-hit_count}/{len(terms)} {kind:6} {label}  [{', '.join(hits)}]")
    print(f"\n{len(tests)} tests mention at least one word. Read the best two or three: compare setup and action.")
    missing = [term for term in terms if not any(term in test[-1] for test in tests)]
    if missing:
        print(f"No test mentions: {', '.join(missing)}. Try a sibling method, the field or the model.")


def statements(node):
    body = node.body
    if isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return body


def audit(modules, ref):
    bodies = collections.defaultdict(list)
    skipped, silent, untagged = [], [], []
    for path, source in read_tests(modules, ref, []):
        if path.endswith(".py"):
            for cls, _bases, node, text in python_tests(path, source):
                where = f"{path}:{node.lineno} {cls}.{node.name}"
                body = statements(node)
                decorators = [ast.unparse(decorator) for decorator in node.decorator_list]
                if body:
                    key = "\n".join(decorators + [ast.dump(statement) for statement in body])
                    bodies[key].append(where)
                first = ast.unparse(body[0]) if body else ""
                if first.startswith("self.skipTest(") or any(re.match(r"(unittest\.)?skip\(", d) for d in decorators):
                    skipped.append(where)
                elif not ASSERT_RX.search(text.split("\n", 1)[-1]):
                    silent.append(where)
        elif path.endswith(".test.js"):
            lines = [
                (source.count("\n", 0, start) + 1, source.count("\n", 0, end) + 1)
                for start, end in device_tagged_spans(source)
            ]
            tests = list(hoot_tests(source))
            bare = [
                test for test in tests
                if not test[3] and not any(first <= test[1] <= last for first, last in lines)
            ]
            if bare:
                note = "  (reads isSmall: check before tagging)" if "isSmall" in source else ""
                untagged.append(f"{path}: {len(bare)} of {len(tests)}{note}")
    sections = (
        ("Identical bodies (the class setup may still differ: read it)",
         ["  ==  ".join(group) for group in bodies.values() if len(group) > 1]),
        ("Skipped unconditionally", skipped),
        ("No visible assertion (may be a deliberate no-crash test)", silent),
        ("HOOT tests without a desktop/mobile/headless tag, so run twice", untagged),
    )
    for title, lines in sections:
        print(f"\n## {title}: {len(lines)}")
        for line in lines:
            print(f"- {line}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("modules", nargs="*")
    parser.add_argument("--terms", default="", help="comma-separated words")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--ref", default="origin/master")
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    terms = [term.strip().lower() for term in args.terms.split(",") if term.strip()]
    if args.audit and args.modules:
        audit(args.modules, args.ref)
    elif terms and not args.audit:
        rank(args.modules, args.ref, terms, args.limit)
    else:
        parser.error("give --terms, or --audit with at least one module")


if __name__ == "__main__":
    main()
