"""Shared Python/git test-inspection helpers for odoo-test-check scripts."""
import ast
import re
import subprocess

from _hoot import ASSERT_RX


def git(repo, *args, stdin=None, text=False):
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, text=text, check=False)


def strip_docstring(body):
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        return body[1:]
    return body


def is_unconditional_skip(body, decorators):
    first = ast.unparse(body[0]) if body else ""
    return first.startswith("self.skipTest(") or any(re.match(r"(unittest\.)?skip\(", d) for d in decorators)


def has_assertion(source_segment):
    return bool(ASSERT_RX.search(source_segment.split("\n", 1)[-1]))


def is_small_note(source):
    return " (reads isSmall: check before tagging)" if "isSmall" in source else ""


def class_tags(node):
    """Constant tag values declared in @tagged(...) decorators on a class node."""
    tags = set()
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Call) and ast.unparse(decorator.func).endswith("tagged"):
            tags |= {arg.value for arg in decorator.args if isinstance(arg, ast.Constant)}
    return tags
