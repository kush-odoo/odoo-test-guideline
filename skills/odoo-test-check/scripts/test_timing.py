#!/usr/bin/env python3
"""Rank where an Odoo test run spends its time, from the run's own stats log.

Odoo records the time and queries of every test and of every setUpClass when the
``odoo.tests.stats`` logger is at DEBUG. This script reads that log and, with --repo,
the test sources (it runs nothing, writes nothing) and lists leads to read, not
verdicts:

- data built in setUp, so before every test (the fastest test is the setUp alone);
- classes on a base that another class of the same module already pays;
- classes whose every test skipped, so the whole setup is wasted;
- classes on a heavy base that read only a few of its records;
- records a shared base builds that no test reads;
- the slowest single tests, and companies or users created inside tests;
- tests that make no query (BaseCase candidates).

    test_timing.py --cmd project,sale_project --db timing-project   # prints the run
    test_timing.py --log run.log --repo ~/Workspace/odoo ~/Workspace/enterprise
    test_timing.py --log run.log --repo ... --draft > findings.md     # write-up skeleton

The savings are estimates: a merged class saves about its setUpClass, a setUp moved to
setUpClass saves about (tests - 1) x the fastest test.
"""
import argparse
import ast
import collections
import functools
import re
import subprocess
import sys
from pathlib import Path

STAT = re.compile(r"^\s+(?P<key>[\w.]+): (?P<time>[\d.]+)s (?P<queries>\d+) queries\s*$")
SKIP = re.compile(r"odoo\.addons\.(?P<module>\w+)\.tests\.(?P<file>[\w.]+): skipped (?P<cls>\w+)\.(?P<method>\w+) : (?P<reason>.*)$")
FIXTURES = ("setUpClass", "tearDownClass")
FRAMEWORK = {"TransactionCase", "HttpCase", "BaseCase", "SingleTransactionCase", "object",
             "MailCommon", "MailCase", "Form", "TestCase", "MockEmail"}
COSTLY_CALL = re.compile(r"res\.company'\]\.create\(|res\.users'\]\.create\(|new_test_user\(")


def parse(log):
    """Return {class_key: {method: (time, queries)}} and {class_key: {method: reason}}."""
    classes = collections.defaultdict(dict)
    skips = collections.defaultdict(dict)
    for line in Path(log).read_text(errors="replace").splitlines():
        m = STAT.match(line)
        if m:
            parts = m["key"].split(".")
            # keys are module, module.file.Class and module.file.Class.method
            if len(parts) >= 4 and (parts[-1].startswith("test") or parts[-1] in FIXTURES):
                classes[".".join(parts[:-1])][parts[-1]] = (float(m["time"]), int(m["queries"]))
            continue
        m = SKIP.search(line)
        if m:
            skips[f"{m['module']}.{m['file']}.{m['cls']}"][m["method"]] = m["reason"].strip()
    return classes, skips


class Sources:
    """Find test classes in the checkouts and read what their setups build."""

    def __init__(self, repos):
        self.repos = [Path(r).expanduser() for r in repos]

    def rel(self, path):
        for repo in self.repos:
            if path.is_relative_to(repo):
                return f"{repo.name}/{path.relative_to(repo)}"
        return str(path)

    @functools.cache
    def tree(self, path):
        return ast.parse(path.read_text())

    def test_file(self, class_key):
        module, *path, _cls = class_key.split(".")
        for repo in self.repos:
            for root in (repo, repo / "addons", repo / "odoo" / "addons"):
                src = root / module / "tests" / Path(*path).with_suffix(".py")
                if src.is_file():
                    return src
        return None

    @functools.cached_property
    def class_index(self):
        """{class name: [files defining it]} over every tests/ folder, from one grep per repo."""
        index = collections.defaultdict(list)
        for repo in self.repos:
            out = subprocess.run(["git", "-C", str(repo), "grep", "-E", r"^class \w+", "--", "*/tests/*.py", "*/tests/**/*.py"],
                                 capture_output=True, text=True).stdout.splitlines()
            for line in out:
                path, _, rest = line.partition(":")
                m = re.match(r"class (\w+)", rest)
                if m and repo / path not in index[m[1]]:
                    index[m[1]].append(repo / path)
        return index

    @functools.cache
    def find(self, name, near=None):
        """(path, ClassDef) of a class by name, preferring the file or module of `near`."""
        hits = list(self.class_index.get(name, []))
        if near:
            hits.sort(key=lambda p: (p != near, p.parent != near.parent))
        for path in hits:
            for node in self.tree(path).body:
                if isinstance(node, ast.ClassDef) and node.name == name:
                    return path, node
        return None

    def chain(self, path, node):
        """The class and its project-specific bases, nearest first."""
        out, todo, seen = [], [(path, node)], set()
        while todo:
            p, n = todo.pop(0)
            if (p, n.name) in seen:
                continue
            seen.add((p, n.name))
            out.append((p, n))
            for base in n.bases:
                name = ast.unparse(base).split(".")[-1]
                if name not in FRAMEWORK and (found := self.find(name, p)):
                    todo.append(found)
        return out

    def klass(self, class_key):
        src = self.test_file(class_key)
        if not src:
            return None
        cls = class_key.split(".")[-1]
        for node in self.tree(src).body:
            if isinstance(node, ast.ClassDef) and node.name == cls:
                return src, node
        return None


def method(node, name):
    return next((f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == name), None)


def install_phase(node):
    """at_install or post_install, from the class's own @tagged (untagged counts as post_install)."""
    tags = set()
    for d in node.decorator_list:
        if isinstance(d, ast.Call) and ast.unparse(d.func).endswith("tagged"):
            tags |= {a.value for a in d.args if isinstance(a, ast.Constant)}
    at = "-post_install" in tags or ("at_install" in tags and "post_install" not in tags)
    return "at_install" if at else "post_install"


def assigned(func, owner):
    """Names set as owner.X = ... in a function."""
    names = set()
    for n in ast.walk(func):
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign)) else []
        for t in targets:
            for e in ast.walk(t):
                if isinstance(e, ast.Attribute) and isinstance(e.value, ast.Name) and e.value.id == owner:
                    names.add(e.attr)
    return names


NOT_RECORDS = {"env", "cr", "uid", "registry", "maxDiff"}


def read_attrs(node):
    return {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)
            and isinstance(n.value, ast.Name) and n.value.id in ("self", "cls")} - NOT_RECORDS


def builds_records(func):
    text = ast.unparse(func)
    return any(k in text for k in (".create(", "new_test_user(", "Form(", "_create_", "copy("))


def summary(classes, skips):
    rows = []
    for key, methods in classes.items():
        tests = {k: v for k, v in methods.items() if k not in FIXTURES}
        setup = methods.get("setUpClass", (0.0, 0))
        teardown = methods.get("tearDownClass", (0.0, 0))
        rows.append({
            "key": key,
            "module": key.split(".")[0],
            "setup": setup[0] + teardown[0],
            "setup_q": setup[1] + teardown[1],
            "tests": len(tests),
            "methods": tests,
            "test_time": sum(t for t, _ in tests.values()),
            "skipped": len(skips.get(key, {})),
            "no_query": bool(tests) and all(q == 0 for _, q in tests.values()),
        })
    return rows


def short(key):
    module, *path, cls = key.split(".")
    return f"{module}/tests/{'/'.join(path)}.py {cls}"


def creates_in_loop(func):
    """A company or user created in a loop, directly or through a local helper the loop calls."""
    helpers = {f.name for f in ast.walk(func) if isinstance(f, ast.FunctionDef)
               and f is not func and COSTLY_CALL.search(ast.unparse(f))}
    for loop in ast.walk(func):
        if isinstance(loop, (ast.For, ast.While)):
            text = ast.unparse(loop)
            if COSTLY_CALL.search(text) or any(re.search(rf"\b{h}\(", text) for h in helpers):
                return True
    return False


def analyse(rows, skips, src):
    """Group the leads; every lead is (saving, title, lines)."""
    leads = collections.defaultdict(list)
    info = {}
    for r in rows:
        found = src.klass(r["key"]) if src else None
        if found:
            info[r["key"]] = (found, src.chain(*found))

    # data built before every test
    for r in rows:
        if r["key"] not in info or r["tests"] < 2:
            continue
        for path, node in info[r["key"]][1]:
            func = method(node, "setUp")
            if func and builds_records(func):
                fastest = min(t for t, _ in r["methods"].values())
                saving = fastest * (r["tests"] - 1)
                if saving >= 0.3:
                    leads["setup"].append((saving, short(r["key"]), [
                        f"setUp at {src.rel(path)}:{func.lineno} ({node.name}) builds records before each of "
                        f"{r['tests']} tests ({r['test_time']:.1f}s; the fastest test, {fastest:.2f}s, is about the setUp alone).",
                        "Move what the tests only read to setUpClass; keep in setUp only what a test changes and needs fresh."]))
                break

    # classes on a base another class of the module already pays
    # a host must have at least the class's direct bases (a TransactionCase test can
    # move into an HttpCase class, not the other way round)
    by_base = collections.defaultdict(list)
    direct = {}
    for r in rows:
        if r["key"] in info and len(info[r["key"]][1]) > 1:
            node = info[r["key"]][0][1]
            direct[r["key"]] = {ast.unparse(b).rsplit(".", 1)[-1] for b in node.bases}
            # an at_install class cannot move into a post_install one, and the other way round
            by_base[(r["module"], info[r["key"]][1][1][1].name, install_phase(node))].append(r)
    for (module, base, _phase), rs in by_base.items():
        if len(rs) < 2:
            continue
        host = max(rs, key=lambda r: r["tests"])
        for r in rs:
            hosts = [h for h in rs if h is not r and (h["tests"], r["key"]) > (r["tests"], h["key"]) and direct[h["key"]] >= direct[r["key"]]]
            if hosts and r["tests"] <= 3 and r["setup"] >= 0.3:
                h = max(hosts, key=lambda h: h["tests"])
                leads["merge"].append((r["setup"], short(r["key"]), [
                    f"{r['tests']} test(s), {r['test_time']:.2f}s, after {r['setup']:.2f}s of setUpClass on {base}, "
                    f"which {short(h['key'])} ({h['tests']} tests) already pays.",
                    "Move the tests and the records they add into that class; check attribute names that clash."]))
        # same base and the same own setUpClass: one class, whatever their size
        seen = {}
        for r in sorted(rs, key=lambda r: -r["tests"]):
            func = method(info[r["key"]][0][1], "setUpClass")
            body = ast.unparse(func) if func else ""
            small = r is not host and r["tests"] <= 3
            same = body in seen and direct[seen[body]["key"]] == direct[r["key"]]
            if body and same and r["setup"] >= 0.3 and not small:
                leads["merge"].append((r["setup"], short(r["key"]), [
                    f"{r['tests']} test(s) with the same setUpClass as {short(seen[body]['key'])} "
                    f"({seen[body]['tests']} tests), on the same base: {r['setup']:.2f}s paid twice for the same records.",
                    "Move the tests into that class."]))
            else:
                seen.setdefault(body, r)
    # a class on another test class of the run repays that class's setUpClass
    run = {r["key"].rsplit(".", 1)[-1]: r for r in rows}
    for r in rows:
        chain = info.get(r["key"], (None, []))[1]
        parent = len(chain) > 1 and run.get(chain[1][1].name)
        if (parent and parent is not r and parent["module"] == r["module"] and r["setup"] >= 1.0
                and install_phase(chain[0][1]) == install_phase(chain[1][1])):
            leads["merge"].append((min(r["setup"], parent["setup"]), short(r["key"]), [
                f"{r['tests']} test(s) on {short(parent['key'])}, a test class of its own ({parent['tests']} tests): "
                f"its {r['setup']:.2f}s of setUpClass runs that class's setUpClass again.",
                "Move the tests into that class, or base both on the common they share."]))

    # every test skipped
    for r in rows:
        if r["tests"] and r["skipped"] >= r["tests"]:
            reason = next(iter(skips[r["key"]].values()))
            leads["skipped"].append((r["setup"], short(r["key"]), [
                f"All {r['tests']} test(s) skip after {r['setup']:.2f}s of setup: \"{reason}\".",
                "Delete the class, or tag it where it can run; name the test that covers the same flow."]))
    for r in rows:
        if 0 < r["skipped"] < r["tests"]:
            for meth, reason in skips[r["key"]].items():
                leads["skipped"].append((r["methods"].get(meth, (0, 0))[0], f"{short(r['key'])}.{meth}",
                                         [f"Skipped: \"{reason}\"."]))

    # heavy base, few records read; the base's cost is the cheapest setup of a class on it
    base_cost = {}
    for r in rows:
        if r["key"] in info and len(info[r["key"]][1]) > 1:
            name = info[r["key"]][1][1][1].name
            base_cost[name] = min(base_cost.get(name, r["setup"]), r["setup"])
    for r in rows:
        if r["key"] not in info or len(info[r["key"]][1]) < 2:
            continue
        cost = base_cost[info[r["key"]][1][1][1].name]
        if cost < 1.5:
            continue
        (path, node), chain = info[r["key"]]
        offered = set()
        for p, n in chain[1:]:
            func = method(n, "setUpClass")
            if func:
                offered |= assigned(func, "cls")
        offered -= NOT_RECORDS
        if len(offered) < 8:
            continue
        own = set()
        func = method(node, "setUpClass")
        if func:
            own = assigned(func, "cls")
        used = (read_attrs(node) & offered) - own
        if len(used) <= max(3, len(offered) // 6):
            leads["heavy"].append((cost * 0.6, short(r["key"]), [
                f"{chain[1][1].name} costs about {cost:.2f}s of setup (the cheapest class on it in this run); "
                f"this class ({r['setup']:.2f}s, {r['tests']} test(s)) "
                f"reads {len(used)} of the {len(offered)} records the base builds: {', '.join(sorted(used)) or 'none'}.",
                "Base it on a lighter common, or create those records itself; check the subclasses first."]))

    # records a shared base builds that no test reads
    if src:
        bases = collections.Counter()
        where = {}
        for key, (_found, chain) in info.items():
            for p, n in chain[1:]:
                bases[(p, n.name)] += 1
                where[(p, n.name)] = n
        candidates = {}
        for (p, name), count in bases.items():
            func = method(where[(p, name)], "setUpClass")
            if count >= 3 and func:
                candidates[(p, name)] = {a for a in assigned(func, "cls") if not a.startswith("_")} - NOT_RECORDS
        dead = unused_attrs(src, set().union(*candidates.values()) if candidates else set())
        for (p, name), attrs in candidates.items():
            count = bases[(p, name)]
            for attr in sorted(attrs & dead):
                leads["unused"].append((0.0, f"{src.rel(p)} {name}.{attr}", [
                    f"Built in setUpClass for the {count} classes on this base in the run; no test file reads .{attr}."]))

    # slow single tests and costly creations inside tests
    # HOOT suites run JS tests: their time is the JS tests', not Python data
    tests = [(t, q, r["key"], m) for r in rows for m, (t, q) in r["methods"].items()
             if not r["key"].endswith(("WebSuite", "MobileWebSuite"))]
    for rank, (t, q, key, meth) in enumerate(sorted(tests, reverse=True)):
        if t < 1.0:
            break
        func = method(info[key][0][1], meth) if key in info else None
        in_loop = func and creates_in_loop(func)
        if rank >= 10 and not in_loop:
            continue
        lines = [f"{t:.2f}s, {q} queries."]
        if q < 300 and t >= 3:
            lines.append("Few queries for the time: likely a one-off cost of the run (the first freeze_time, "
                         "browser or asset build), not this test; rerun it alone before acting.")
        if key in info:
            func = method(info[key][0][1], meth)
            if func:
                body = ast.unparse(func)
                loops = [n for n in ast.walk(func) if isinstance(n, (ast.For, ast.While))]
                if creates_in_loop(func):
                    lines.append("Creates companies or users inside a loop: create them once before it.")
                elif COSTLY_CALL.search(body):
                    lines.append("Creates a company or users: reuse the class's, or add_company('base.test_company_template', ...).")
                elif loops:
                    lines.append("Loops: check whether every pass tests something new.")
                if "start_tour(" in body:
                    lines.append("A tour: check that Python or HOOT cannot fail on the same bug (odoo-test-guideline).")
                lines[0] = f"{src.rel(info[key][0][0])}:{func.lineno} " + lines[0]
        leads["slow"].append((t * 0.5, f"{short(key)}.{meth}", lines))
    if src:
        for key, ((path, node), _chain) in info.items():
            hits = [f for f in node.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test")
                    and "res.company'].create(" in ast.unparse(f)]
            if len(hits) >= 2:
                leads["company"].append((0.35 * len(hits), short(key), [
                    f"{len(hits)} tests create a company ({', '.join(f'{h.name}:{h.lineno}' for h in hits)}), about 0.35s each.",
                    "Create one in setUpClass with add_company('base.test_company_template', {...})."]))

    for r in rows:
        if r["no_query"] and r["tests"] >= 3:
            leads["no_db"].append((r["setup"], short(r["key"]), [
                f"{r['tests']} tests make no query; setUpClass {r['setup']:.2f}s.",
                "Subclass odoo.tests.common.BaseCase if setUpClass needs no database either."]))
    return leads


def unused_attrs(src, attrs):
    """The attributes no test line reads (a line that only assigns cls.X = ... does not count)."""
    if not attrs:
        return set()
    pattern = r"\.(" + "|".join(sorted(attrs)) + r")\b"
    read = set()
    for repo in src.repos:
        out = subprocess.run(["git", "-C", str(repo), "grep", "-h", "-E", pattern, "--", "*/tests/*.py", "*/tests/**/*.py"],
                             capture_output=True, text=True).stdout.splitlines()
        for line in out:
            # cls.a = ..., or cls.a, cls.b = ...: the names on the left are written, not read
            left = re.match(r"\s*(cls\.\w+(?:\s*,\s*cls\.\w+)*)\s*=(?!=)", line)
            end = left.end(1) if left else 0
            for m in re.finditer(pattern, line):
                if m.start() >= end:
                    read.add(m[1])
    return set(attrs) - read


SECTIONS = [
    ("setup", "Changes: data built before every test"),
    ("merge", "Changes: classes to merge"),
    ("skipped", "Changes: tests that always skip"),
    ("heavy", "Changes: bases heavier than needed"),
    ("unused", "Changes: records nobody reads"),
    ("company", "Changes: companies, users and views"),
    ("slow", "Changes: slow single tests"),
    ("no_db", "Changes: tests without a database"),
]

WHY = {
    "setup": "Records built in setUp are rebuilt before every test. In setUpClass they are built once, "
             "and each test still runs in its own savepoint, which is rolled back: tests do not see each "
             "other's changes either way. Keep setUp only for what a test really needs fresh.",
    "merge": "Every test class pays its base's setUpClass again. A class with one test pays all of that "
             "for one test; adding the test to an existing class with the same base costs nothing.",
    "heavy": "Inheriting a common only for a few of its records costs its whole setup. A class that "
             "invoices nothing does not need an accounting base: the lighter common, or the records the "
             "test uses, are enough.",
    "company": "res.company.create() costs about 0.35 s and 700 queries (partner, sequences, default "
               "records of every installed module). The add_company('base.test_company_template', {...}) "
               "fixture is much cheaper, and creating users once instead of in every loop pass saves the "
               "same kind of cost.",
}

CHECK = """## How to check the result

Run the touched classes before and after, with --test-tags. The log line N post-tests in X s, Y queries gives the comparison. Put the before and after numbers in the commit message.
Read the log for WARNING lines, not only failures: runbot reports a test that logs a warning as failed.
A moved test must keep its assertions. A deleted test must be covered by the test named here.
Paths and line numbers are those of {ref}: on another branch, find the test by its name."""


def draft(rows, leads, ref, target):
    total = sum(s for items in leads.values() for s, *_ in items if s >= 0.3)
    print(f"<One sentence: what these tests do that costs time.> Fixing these saves about {total:.0f} s per build.\n")
    print(f"Target: {target}.\n")
    why = [WHY[k] for k, _ in SECTIONS if k in WHY and leads.get(k)]
    if why:
        print("## Why it is slow\n")
        print("\n\n".join(why) + "\n")
    for key, title in SECTIONS:
        items = sorted(leads.get(key, []), key=lambda i: -i[0])
        if not items:
            continue
        print(f"## {title}\n")
        for saving, name, lines in items:
            est = f" (≈{saving:.1f} s)" if saving >= 0.1 else ""
            print(f"### <title>{est}\n{name}: " + " ".join(lines) + "\n")
    print(CHECK.format(ref=ref))


def report(rows, leads, top):
    total_setup = sum(r["setup"] for r in rows)
    total_tests = sum(r["test_time"] for r in rows)
    print(f"# {len(rows)} classes, {sum(r['tests'] for r in rows)} tests: "
          f"setUpClass {total_setup:.1f}s, tests {total_tests:.1f}s\n")
    by_module = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in rows:
        by_module[r["module"]][0] += r["tests"]
        by_module[r["module"]][1] += r["setup"]
        by_module[r["module"]][2] += r["test_time"]
    print("## Per module")
    for module, (n, s, t) in sorted(by_module.items(), key=lambda kv: -kv[1][1] - kv[1][2]):
        print(f"- {module}: {n} tests, setup {s:.1f}s, tests {t:.1f}s")
    print(f"\n## Classes by setUpClass time (top {top})")
    for r in sorted(rows, key=lambda r: -r["setup"])[:top]:
        skipped = f", {r['skipped']} skipped" if r["skipped"] else ""
        print(f"- {r['setup']:.2f}s, {r['setup_q']} queries | {r['tests']} tests {r['test_time']:.2f}s{skipped} | {short(r['key'])}")
    for key, title in SECTIONS:
        items = sorted(leads.get(key, []), key=lambda i: -i[0])
        if items:
            print(f"\n## {title.removeprefix('Changes: ').capitalize()}: {len(items)}")
            for saving, name, lines in items:
                print(f"- ≈{saving:.1f}s | {name} | " + " ".join(lines))


def command(modules, db, addons):
    mods = [m.strip() for m in modules.split(",") if m.strip()]
    tags = ",".join(f"/{m}" for m in mods)
    print(f"./odoo-bin --addons-path={addons} -d {db} -i {','.join(mods)} "
          f"--test-tags '{tags}' --stop-after-init --log-handler odoo.tests.stats:DEBUG --logfile <log>")
    print("Run it from the odoo checkout on a fresh database; it creates and fills that database. "
          "Two runs at once need different --http-port values.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--log", nargs="*", default=[], help="logs of runs made with --log-handler odoo.tests.stats:DEBUG")
    p.add_argument("--repo", nargs="*", default=[], help="checkouts holding the test sources (odoo, enterprise)")
    p.add_argument("--top", type=int, default=15)
    p.add_argument("--draft", action="store_true", help="print a write-up skeleton instead of the lead list")
    p.add_argument("--target", default="master")
    p.add_argument("--ref", default="the checkout the run used")
    p.add_argument("--cmd", metavar="MODULES", help="print the odoo-bin command for these comma-separated modules")
    p.add_argument("--db", default="test-timing-TestAI")
    p.add_argument("--addons", default="addons,../enterprise")
    args = p.parse_args()
    if args.cmd:
        command(args.cmd, args.db, args.addons)
        return
    if not args.log:
        p.error("--log or --cmd is required")
    classes, skips = collections.defaultdict(dict), collections.defaultdict(dict)
    for log in args.log:
        c, s = parse(log)
        for k, v in c.items():
            classes[k].update(v)
        for k, v in s.items():
            skips[k].update(v)
    if not classes:
        sys.exit("no per-class stats in the log: run with --log-handler odoo.tests.stats:DEBUG")
    rows = summary(classes, skips)
    leads = analyse(rows, skips, Sources(args.repo) if args.repo else None)
    if args.draft:
        draft(rows, leads, args.ref, args.target)
    else:
        report(rows, leads, args.top)


if __name__ == "__main__":
    main()
