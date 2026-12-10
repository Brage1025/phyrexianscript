"""The host recursion ceiling must agree on both engines.

``PHYX_RECURSION`` is 256 here, the smallest ceiling these programs still
finish under quickly. Repeat counts differ (``cnt x248`` against ``cnt x30``)
because the compiled engine spends one host frame per call and the
tree-walker several. The tests compare the fault after that count is
normalised, and they do not require the same depth.
"""

from __future__ import annotations

import io
import os
import re
import unittest

from phyx.errors import PhyrexianError, RuntimeFault, format_error
from phyx.interpreter import Interpreter
from phyx.parser import parse
from phyx.repl import Repl

_MESSAGE = "the abilities called each other too deeply"
_CEILING = "256"

# One program. The call and the ability are compiled together.
_SELF = "^ťe-cnt:\n    ^lo-cnt-'iţpənn.\n^lo-cnt.\n"
_MUTUAL = "^ťe-a:\n    ^lo-b-'iţpənn.\n^ťe-b:\n    ^lo-a-'iţpənn.\n^lo-a.\n"

# The ability is exported by an earlier sentence and called by a later one.
_SELF_EARLIER = ("^ťe-cnt:\n    ^lo-cnt-'iţpənn.\n", "^lo-cnt.\n")
_MUTUAL_EARLIER = (
    "^ťe-a:\n    ^lo-b-'iţpənn.\n^ťe-b:\n    ^lo-a-'iţpənn.\n",
    "^lo-a.\n",
)
# h first, g calling h second, and the recursion lives in h.
_CHAIN = (
    "^ťe-h:\n    ^lo-h-'iţpənn.\n",
    "^ťe-g:\n    ^lo-h-'iţpənn.\n",
    "^lo-g.\n",
)

_CATCH = '^ťe-cnt:\n    ^lo-cnt-\'iţpənn.\n^baqilx:\n    ^lo-cnt.\n^qit:\n    !dekp.\n!"after".\n'
_CATCH_LATER = (
    "^ťe-cnt:\n    ^lo-cnt-'iţpənn.\n",
    '^baqilx:\n    ^lo-cnt.\n^qit:\n    !dekp.\n!"after".\n',
)
_INSIDE = '^ťe-cnt:\n    ^baqilx:\n        ^lo-cnt-\'iţpənn.\n    ^qit:\n        !dekp.\n^lo-cnt.\n!"after".\n'
_NESTED = (
    "^ťe-cnt:\n"
    "    ^lo-cnt-'iţpənn.\n"
    "^baqilx:\n"
    "    ^baqilx:\n"
    "        ^lo-cnt.\n"
    "    ^qit:\n"
    "        !dekp.\n"
    '    !"mid".\n'
    "^qit:\n"
    '    !"outer".\n'
    '!"after".\n'
)
_BARE = '^ťe-cnt:\n    ^lo-cnt-\'iţpənn.\n^baqilx:\n    ^lo-cnt.\n!"after".\n'
_BARE_LATER = (
    "^ťe-cnt:\n    ^lo-cnt-'iţpənn.\n",
    '^baqilx:\n    ^lo-cnt.\n!"after".\n',
)

# The handler runs, then calls cnt again. That second overflow is uncaught.
_AGAIN = '^ťe-cnt:\n    ^lo-cnt-\'iţpənn.\n^baqilx:\n    ^lo-cnt.\n^qit:\n    !"again".\n    ^lo-cnt.\n!"after".\n'
# The inner handler overflows. The outer baqilx catches that second fault.
_AGAIN_OUTER = (
    "^ťe-cnt:\n"
    "    ^lo-cnt-'iţpənn.\n"
    "^baqilx:\n"
    "    ^baqilx:\n"
    "        ^lo-cnt.\n"
    "    ^qit:\n"
    "        ^lo-cnt.\n"
    "^qit:\n"
    "    !dekp.\n"
    '!"after".\n'
)
# The baqilx sits inside the recursive ability, near the ceiling. Its handler
# calls a second ability that overflows. The second fault propagates out.
_INSIDE_AGAIN = (
    "^ťe-cnt:\n"
    "    ^baqilx:\n"
    "        ^lo-cnt-'iţpənn.\n"
    "    ^qit:\n"
    "        ^lo-deep-'iţpənn.\n"
    "^ťe-deep:\n"
    "    ^lo-deep-'iţpənn.\n"
    "^lo-cnt.\n"
)

_CAUGHT = _MESSAGE + "\nafter\n"


def _normalise_shown(text: str) -> str:
    """Fold engine-specific depths so the formatted faults can be compared.

    ``cnt x248`` and ``cnt x30`` become ``cnt xN``. A repeating cycle
    (``a → b → a → b``) becomes one cycle. The depth itself is not required
    to match.
    """
    text = re.sub(r"x\d+", "xN", text)
    marker = "in abilities: "
    if marker not in text:
        return text
    head, stack = text.split(marker, 1)
    stack_line, newline, rest = stack.partition("\n")
    parts = [part.strip() for part in stack_line.split("→")]
    names = [re.sub(r" xN$", "", part) for part in parts]
    cycle = names
    for size in range(1, len(names)):
        candidate = names[:size]
        if all(names[i] == candidate[i % size] for i in range(len(names))):
            cycle = candidate
            break
    if len(cycle) == 1 and "xN" in stack_line:
        shown = cycle[0] + " xN"
    else:
        shown = " → ".join(cycle)
    tail = newline + rest if newline else ""
    return head + marker + shown + tail


def _run(chunks: tuple[str, ...], *, treewalk: bool, persistent: bool = True):
    """Run ``chunks`` on one persistent interpreter. Return stdout, error, text."""
    out = io.StringIO()
    interp = Interpreter(stdout=out, persistent=persistent, treewalk=treewalk)
    for source in chunks:
        program = parse(source, known_functions=interp.known_functions())
        try:
            interp.run(program)
        except PhyrexianError as err:
            return out.getvalue(), err, format_error(err, source)
        except BaseException as err:
            return out.getvalue(), err, "PYTHON:" + type(err).__name__
    return out.getvalue(), None, ""


def _view(result):
    stdout, err, shown = result
    if not isinstance(err, RuntimeFault):
        kind = "none" if err is None else type(err).__name__
        return (stdout, kind, None, None, shown)
    first = err.frames[0] if err.frames else "<empty>"
    return (stdout, err.message, err.line, first, _normalise_shown(shown))


class RecursionCeilingTests(unittest.TestCase):
    def setUp(self):
        self._previous = os.environ.get("PHYX_RECURSION")
        os.environ["PHYX_RECURSION"] = _CEILING

    def tearDown(self):
        if self._previous is None:
            os.environ.pop("PHYX_RECURSION", None)
        else:
            os.environ["PHYX_RECURSION"] = self._previous

    def _both(self, chunks: tuple[str, ...], *, persistent: bool = True):
        compiled = _run(chunks, treewalk=False, persistent=persistent)
        walked = _run(chunks, treewalk=True, persistent=persistent)
        return compiled, walked

    def _require_uncaught(self, result) -> RuntimeFault:
        _stdout, err, shown = result
        self.assertIsInstance(err, RuntimeFault, shown)
        assert isinstance(err, RuntimeFault)
        self.assertEqual(err.message, _MESSAGE, shown)
        self.assertIsNone(err.line, shown)
        self.assertIsNone(err.col, shown)
        self.assertNotIn("(line ", shown)
        self.assertNotIn("|", shown)
        self.assertNotIn("^", shown)
        self.assertIn("in abilities:", shown)
        self.assertTrue(err.frames, shown)
        return err

    def _assert_uncaught(self, chunks: tuple[str, ...], *, persistent: bool = True) -> None:
        compiled, walked = self._both(chunks, persistent=persistent)
        self.assertEqual(walked[0], "")
        self.assertEqual(compiled[0], "", compiled[2])
        walked_err = self._require_uncaught(walked)
        compiled_err = self._require_uncaught(compiled)
        self.assertEqual(compiled_err.frames[0], walked_err.frames[0])
        self.assertEqual(
            _view(compiled),
            _view(walked),
            f"compiled:\n{compiled[2]}\nwalker:\n{walked[2]}",
        )

    def _assert_caught(self, chunks: tuple[str, ...], expected: str) -> None:
        compiled, walked = self._both(chunks)
        for label, result in (("compiled", compiled), ("tree-walker", walked)):
            stdout, err, shown = result
            self.assertIsNone(err, f"{label}\n{shown}\nstdout {stdout!r}")
            self.assertEqual(stdout, expected, label)
        self.assertEqual(compiled[0], walked[0])

    def test_uncaught_same_sentence(self):
        for persistent in (False, True):
            with self.subTest(kind="self", persistent=persistent):
                self._assert_uncaught((_SELF,), persistent=persistent)
            with self.subTest(kind="mutual", persistent=persistent):
                self._assert_uncaught((_MUTUAL,), persistent=persistent)

    def test_uncaught_defined_earlier(self):
        # persistent=True chunks: each sentence is its own program, and the
        # ability was exported. Compiled currently reports a line and no stack.
        cases = {
            "self": _SELF_EARLIER,
            "mutual": _MUTUAL_EARLIER,
            "chain": _CHAIN,
        }
        for name, chunks in cases.items():
            with self.subTest(name=name):
                self._assert_uncaught(chunks, persistent=True)

    def test_caught(self):
        cases = {
            "calling sentence": (_CATCH_LATER, _CAUGHT),
            "same sentence": ((_CATCH,), _CAUGHT),
            "inside the ability": ((_INSIDE,), _CAUGHT),
            "nested": ((_NESTED,), _MESSAGE + "\nmid\nafter\n"),
            "no handler": ((_BARE,), "after\n"),
            "no handler, ability defined earlier": (_BARE_LATER, "after\n"),
        }
        for name, (chunks, expected) in cases.items():
            with self.subTest(name=name):
                self._assert_caught(chunks, expected)

    def test_repl_continues_after_uncaught_fault(self):
        lines = [
            "^ťe-cnt:",
            "    ^lo-cnt-'iţpənn.",
            "",
            "^lo-cnt.",
            '!"next".',
        ]
        shown = {}
        for treewalk in (False, True):
            out = io.StringIO()
            repl = Repl(stdout=out, intro=False)
            repl.interp._treewalk = treewalk
            repl.run(lines)
            shown[treewalk] = out.getvalue()
        compiled = shown[False]
        walked = shown[True]
        for label, text in (("compiled", compiled), ("tree-walker", walked)):
            self.assertIn(_MESSAGE, text, label)
            self.assertNotIn("(line ", text, label)
            self.assertNotIn("|", text, label)
            self.assertIn("in abilities:", text, label)
            self.assertIn("next\n", text, label)
        self.assertEqual(_normalise_shown(compiled), _normalise_shown(walked))

    def test_handler_overflows_again(self):
        # Tree-walker: the handler prints "again", then cnt overflows a second
        # time. That fault is uncaught, has no line, and names cnt. "after"
        # does not run. The count in the stack depends on the engine.
        compiled, walked = self._both((_AGAIN,))
        self.assertEqual(walked[0], "again\n")
        self.assertEqual(compiled[0], "again\n", compiled[2])
        self._require_uncaught(walked)
        self._require_uncaught(compiled)
        self.assertEqual(compiled[1].frames[0], walked[1].frames[0])
        self.assertEqual(_normalise_shown(compiled[2]), _normalise_shown(walked[2]))

        # The second fault propagates to the enclosing baqilx. dekp is the
        # same message, and execution continues.
        self._assert_caught((_AGAIN_OUTER,), _CAUGHT)

        # Inside the recursive ability the handler is still near the ceiling.
        # The second fault names cnt, then deep, and is not swallowed.
        compiled, walked = self._both((_INSIDE_AGAIN,))
        self._require_uncaught(walked)
        self._require_uncaught(compiled)
        self.assertEqual(compiled[1].frames[0], "cnt")
        self.assertEqual(walked[1].frames[0], "cnt")
        self.assertEqual(_normalise_shown(compiled[2]), _normalise_shown(walked[2]))
        self.assertIn("deep", _normalise_shown(walked[2]))
