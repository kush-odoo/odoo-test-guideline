"""Reading test sources, shared by check_changed_tests.py and find_test_home.py."""
import re

HOOT_START_RX = re.compile(r"^[ \t]*test\b(?=[.(])", re.M)
HOOT_NAME_RX = re.compile(r"""\(\s*(["'`])(.+?)\1\s*,""", re.S)
DEVICE_RX = re.compile(r"""["'`](desktop|mobile|headless)["'`]""")
DESCRIBE_TAGS_RX = re.compile(r"^[ \t]*describe\.tags\(([^)]*)\)", re.M)
DESCRIBE_CURRENT_RX = re.compile(r"describe\.current\.tags\(([^)]*)\)")
DESCRIBE_CALL_RX = re.compile(r"^[ \t]*describe\s*\(", re.M)
ASSERT_RX = re.compile(r"assert|fail\(|start_\w*tour|browser_js|self\._?(?:check|test|verify|run|validate)|with self\.")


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
    for start, end in zip(starts, [*starts[1:], len(source)]):
        text = source[start:end]
        name = HOOT_NAME_RX.search(text)
        head = text[:name.start()] if name else text
        if re.match(r"\s*test\.tags\([^)]*\)\s*;?\s*$", text) or not name:
            pending += text
            continue
        line = source.count("\n", 0, start) + 1
        yield name.group(2), line, text, set(DEVICE_RX.findall(pending + head))
        pending = ""


def untagged_tests(source):
    """([(line, name)] of the HOOT tests with no desktop/mobile/headless tag, number of tests)."""
    spans = [(source.count("\n", 0, start) + 1, source.count("\n", 0, end) + 1) for start, end in device_tagged_spans(source)]
    tests = list(hoot_tests(source))
    return [(line, name) for name, line, _text, devices in tests
            if not devices and not any(first <= line <= last for first, last in spans)], len(tests)
