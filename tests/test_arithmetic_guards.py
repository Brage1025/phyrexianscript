"""Operand checks that cannot fail may be omitted. Results must not change.

A numeral needs no kind test. A truth literal still does: ``bool`` is its
own kind. The other operand keeps its test, and the helper still names the
first bad operand. Locals that are not provably numbers keep theirs too.

A parameter keeps its check until an earlier operation in that ability has
accepted it as a number. Later code keeps the check when that operation
does not dominate it.
"""

from __future__ import annotations

import io
import unittest

from phyx.compiler import compile_to_python
from phyx.parser import parse
from phyx.repl import Repl
from phyx.values import format_number

try:
    from test_engine_parity import run_both
except ImportError:  # ``python -m unittest tests.test_arithmetic_guards``
    from tests.test_engine_parity import run_both


_NUM = "asərθ (number)"
_TEXT = "rukx (text)"
_LIST = "ťewn (list)"
_TRUTH = "wija'x (truth)"
_ABILITY = "ɣwi't (ability)"
_VOID = "əixiww (void)"
_BOOK = "tekt (book)"
_LINE = 4

_FIB = "^ťe-n-fib:\n    ^ba-n-2-grmɒɣg:\n        ^lo-n-'iţpənn.\n    ^lo-n-1-mɒɣg-fib-n-2-mɒɣg-fib-babg-'iţpənn.\n"


def _line(source: str, needle: str) -> int:
    for number, line in enumerate(source.splitlines(), 1):
        if needle in line:
            return number
    raise AssertionError(needle)


class Operand:
    def __init__(self, phrase: str, kind: str, value: object) -> None:
        self.phrase = phrase
        self.kind = kind
        self.value = value


class _AbilityMark:
    """Not a str: an ability must not be treated as text that ``tøwp`` repeats."""


_LIT = Operand("2", _NUM, 2)
_OTHERS = (
    Operand("3", _NUM, 3),
    Operand('"ab"', _TEXT, "ab"),
    Operand("1-1-ťewn", _LIST, [1]),
    Operand("əxbytp", _TRUTH, True),
    Operand("worker-naķm", _ABILITY, _AbilityMark()),
)
_ZERO = Operand("0", _NUM, 0)
_NEG = Operand("əx1", _NUM, -1)
_ARITH = ("babg", "mɒɣg", "tøwp", "χɬkevk", "geft", "lu'f", "ķus'ər", "əxķus'ər")
_COMPARE = ("grmɒɣg", "korxgr", "ǆ'ynpp")
_BINARY = _ARITH[:6] + _COMPARE


def _program(phrase: str) -> str:
    return f"^ťe-worker:\n    ^lo-1-'iţpənn.\n^ťe-f:\n    ^lo-{phrase}-'iţpənn.\n!f.\n"


def _is_int(value: object) -> bool:
    return type(value) is int


def _spoken_number(value: int) -> str:
    return format_number(value) + "\n"


def _spoken_list(items: list) -> str:
    parts = [format_number(item) if type(item) is int else str(item) for item in items]
    parts += [format_number(len(items)), "ťewn"]
    return "-".join(parts) + "\n"


def _truth(flag: bool) -> str:
    return ("əxbytp" if flag else "bytp") + "\n"


def _need(verb: str, kind: str) -> str:
    return f"'{verb}' needs a number, got {kind}"


def _expect_binary(verb: str, left: Operand, right: Operand) -> str:
    """Stdout, including the newline, or the fault message."""
    if verb == "babg":
        if _is_int(left.value) and _is_int(right.value):
            return _spoken_number(left.value + right.value)  # type: ignore[operator]
        return f"cannot add {left.kind} and {right.kind}"
    if verb == "tøwp":
        if _is_int(left.value) and _is_int(right.value):
            return _spoken_number(left.value * right.value)  # type: ignore[operator]
        if type(left.value) is str and _is_int(right.value):
            return left.value * right.value + "\n"  # type: ignore[operator]
        if type(left.value) is list and _is_int(right.value):
            return _spoken_list(left.value * right.value)  # type: ignore[operator]
        return f"cannot multiply {left.kind} and {right.kind}"
    if verb in ("mɒɣg", "χɬkevk", "geft", "lu'f"):
        if not _is_int(left.value):
            return _need(verb, left.kind)
        if not _is_int(right.value):
            return _need(verb, right.kind)
        assert _is_int(left.value) and _is_int(right.value)
        if verb == "mɒɣg":
            return _spoken_number(left.value - right.value)  # type: ignore[operator]
        if verb == "χɬkevk":
            if right.value == 0:
                return "nothing can be distributed into zero parts"
            return _spoken_number(left.value // right.value)  # type: ignore[operator]
        if verb == "geft":
            if right.value == 0:
                return "nothing remains when dividing by zero"
            return _spoken_number(left.value % right.value)  # type: ignore[operator]
        if right.value < 0:
            return "lu'f (energize) cannot raise to a negative power"
        if right.value > 10_000:
            return "lu'f (energize): the exponent is too great"
        return _spoken_number(left.value**right.value)  # type: ignore[operator]
    if verb in ("grmɒɣg", "korxgr"):
        if _is_int(left.value) and _is_int(right.value):
            less = left.value < right.value  # type: ignore[operator]
            return _truth(less if verb == "grmɒɣg" else not less and left.value != right.value)
        if type(left.value) is str and type(right.value) is str:
            less = left.value < right.value
            return _truth(less if verb == "grmɒɣg" else left.value > right.value)
        return f"'{verb}' cannot order {left.kind} and {right.kind}"
    if verb == "ǆ'ynpp":
        same = type(left.value) is type(right.value) and left.value == right.value
        return _truth(bool(same))
    raise AssertionError(verb)  # pragma: no cover


def _expect_unary(verb: str, operand: Operand) -> str:
    if not _is_int(operand.value):
        return _need(verb, operand.kind)
    assert _is_int(operand.value)
    if verb == "ķus'ər":
        return _spoken_number(operand.value * 2)
    if verb == "əxķus'ər":
        return _spoken_number(operand.value // 2)
    raise AssertionError(verb)  # pragma: no cover


class GuardParityTests(unittest.TestCase):
    def _check(self, phrase: str, expected: str) -> None:
        source = _program(phrase)
        compiled, walked = run_both(source)
        self.assertEqual(
            compiled,
            walked,
            f"{phrase}\ncompiled: {compiled!r}\ntree-walker: {walked!r}",
        )
        stdout, fault = compiled
        if (
            expected.startswith("cannot ")
            or expected.startswith("'")
            or expected.startswith("nothing ")
            or expected.startswith("lu'f ")
        ):
            self.assertIsNotNone(fault, phrase)
            assert fault is not None
            self.assertEqual(fault[0], "RuntimeFault", phrase)
            self.assertEqual(fault[1], expected, phrase)
            self.assertEqual(fault[2], _LINE, phrase)
            self.assertFalse(str(fault).startswith("PYTHON:"), phrase)
        else:
            self.assertIsNone(fault, (phrase, fault))
            self.assertEqual(stdout, expected, phrase)

    def test_literal_with_each_kind_names_the_same_operand(self) -> None:
        four = Operand("4", _NUM, 4)
        for verb in _BINARY:
            for other in _OTHERS:
                self._check(f"{_LIT.phrase}-{other.phrase}-{verb}", _expect_binary(verb, _LIT, other))
                self._check(f"{other.phrase}-{_LIT.phrase}-{verb}", _expect_binary(verb, other, _LIT))
        for verb in ("ķus'ər", "əxķus'ər"):
            self._check(f"{four.phrase}-{verb}", _expect_unary(verb, four))
            for other in _OTHERS:
                if other.kind == _NUM:
                    continue
                self._check(f"{other.phrase}-{verb}", _expect_unary(verb, other))

    def test_zero_and_negative_still_name_the_first_bad_operand(self) -> None:
        text = _OTHERS[1]
        truth = _OTHERS[3]
        self._check(f"{text.phrase}-{_ZERO.phrase}-χɬkevk", _expect_binary("χɬkevk", text, _ZERO))
        self._check(f"{truth.phrase}-{_ZERO.phrase}-geft", _expect_binary("geft", truth, _ZERO))
        self._check(f"{_LIT.phrase}-{_ZERO.phrase}-χɬkevk", _expect_binary("χɬkevk", _LIT, _ZERO))
        self._check(f"{_ZERO.phrase}-{_LIT.phrase}-geft", _expect_binary("geft", _ZERO, _LIT))
        self._check(f"{text.phrase}-{_NEG.phrase}-lu'f", _expect_binary("lu'f", text, _NEG))
        self._check(f"{_LIT.phrase}-{_NEG.phrase}-lu'f", _expect_binary("lu'f", _LIT, _NEG))
        self._check(f"{_NEG.phrase}-{_LIT.phrase}-lu'f", _expect_binary("lu'f", _NEG, _LIT))

    def test_text_and_list_results_stay_text_and_list(self) -> None:
        self._check('"a"-"b"-babg', "ab\n")
        self._check('"a"-"b"-grmɒɣg', "əxbytp\n")
        self._check('"b"-"a"-korxgr', "əxbytp\n")
        self._check("1-1-ťewn-2-1-ťewn-babg", "1-2-2-ťewn\n")

    def test_each_kind_faults_like_the_tree_walker(self) -> None:
        """Every arithmetic verb, each kind, on the compiled engine and the walker."""
        number = Operand("4", _NUM, 4)
        for verb in _ARITH:
            if verb in ("ķus'ər", "əxķus'ər"):
                for operand in (number, *_OTHERS):
                    if operand.kind == _NUM and operand.value == 3:
                        continue
                    self._check(f"{operand.phrase}-{verb}", _expect_unary(verb, operand))
                continue
            for other in (number, *_OTHERS):
                self._check(f"{other.phrase}-{_LIT.phrase}-{verb}", _expect_binary(verb, other, _LIT))
                self._check(f"{_LIT.phrase}-{other.phrase}-{verb}", _expect_binary(verb, _LIT, other))

    def test_literal_operand_drops_only_its_own_check(self) -> None:
        py = compile_to_python(parse("^ťe-n-f:\n    ^lo-n-1-babg-'iţpənn.\n!1-f.\n"))
        self.assertIn("type(n) is int", py)
        self.assertNotIn("type(1) is int", py)
        self.assertIn("_add(", py)
        py = compile_to_python(parse("^ťe-n-f:\n    ^lo-2-n-mɒɣg-'iţpənn.\n!1-f.\n"))
        self.assertIn("type(n) is int", py)
        self.assertNotIn("type(2) is int", py)
        self.assertIn("_sub(", py)
        py = compile_to_python(parse("^ťe-n-f:\n    ^lo-n-əx2-babg-'iţpənn.\n!1-f.\n"))
        self.assertIn("type(n) is int", py)
        self.assertNotIn("type((-2))", py)
        self.assertIn("_add(", py)
        py = compile_to_python(parse("^ťe-n-f:\n    ^lo-n-2-χɬkevk-'iţpənn.\n!1-f.\n"))
        self.assertIn("type(n) is int and 2", py)
        self.assertNotIn("type(2)", py)
        self.assertIn("_div(", py)

    def test_truth_literal_keeps_its_check(self) -> None:
        py = compile_to_python(parse("^ťe-n-f:\n    ^lo-n-əxbytp-babg-'iţpənn.\n!1-f.\n"))
        self.assertIn("type(True) is int", py)
        self.assertIn("_add(", py)

    def test_number_only_local_and_a_text_assignment(self) -> None:
        summed = (
            "^ťe-k-sum:\n"
            "    ^xe-0-s-ţə''.\n"
            "    ^xe-0-i-ţə''.\n"
            "    ^baxuφ-i-k-grmɒɣg:\n"
            "        ^xe-s-i-babg-s-ţə''.\n"
            "        ^xe-i-1-babg-i-ţə''.\n"
            "    ^lo-s-'iţpənn.\n"
            "!5-sum.\n"
        )
        compiled, walked = run_both(summed)
        self.assertEqual(compiled, walked)
        self.assertEqual(compiled, ("0a\n", None))
        self._agree_source(
            "^ťe-n-f:\n    ^xe-2-s-ţə''.\n    ^ba-n:\n        ^xe-\"a\"-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!0-f.\n!1-f.\n",
            "3\n",
            "cannot add rukx (text) and asərθ (number)",
            5,
        )

    def test_text_in_a_loop_and_in_a_nested_position(self) -> None:
        self._agree_source(
            "^ťe-n-f:\n"
            "    ^xe-2-s-ţə''.\n"
            "    ^xe-0-i-ţə''.\n"
            "    ^baxuφ-i-n-grmɒɣg:\n"
            "        ^xe-\"a\"-s-ţə''.\n"
            "        ^xe-i-1-babg-i-ţə''.\n"
            "    ^lo-s-1-babg-'iţpənn.\n"
            "!0-f.\n"
            "!1-f.\n",
            "3\n",
            "cannot add rukx (text) and asərθ (number)",
            7,
        )
        self._agree_source(
            "^ťe-n-f:\n"
            "    ^xe-2-s-ţə''.\n"
            "    ^ba-n:\n"
            "        ^baxuφ-n:\n"
            "            ^xe-\"z\"-s-ţə''.\n"
            "            ^xe-lups.\n"
            "    ^lo-s-1-babg-'iţpənn.\n"
            "!0-f.\n"
            "!1-f.\n",
            "3\n",
            "cannot add rukx (text) and asərθ (number)",
            7,
        )

    def test_loop_counter_if_only_and_unassigned(self) -> None:
        self._agree_source(
            "^ťe-f:\n    ^xe-0-s-ţə''.\n    ^aχəw'-i-dl-4-ronɣ:\n        ^xe-s-i-babg-s-ţə''.\n    ^lo-s-'iţpənn.\n!f.\n",
            "6\n",
            None,
            None,
        )
        self._agree_source(
            "^ťe-n-f:\n    ^ba-n:\n        ^xe-4-s-ţə''.\n    ^lo-s-'iţpənn.\n!1-f.\n!0-f.\n",
            "4\n",
            "unknown word 's'",
            4,
        )
        self._agree_source(
            "^ťe-f:\n    ^lo-s-'iţpənn.\n!f.\n",
            "",
            "unknown word 's'",
            2,
        )

    def test_truth_where_a_number_is_needed_and_a_large_sum(self) -> None:
        self._agree_source(
            "^ťe-f:\n    ^xe-əxbytp-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!f.\n",
            "",
            "cannot add wija'x (truth) and asərθ (number)",
            3,
        )
        huge = 1 << 101
        self._agree_source(
            "^ťe-f:\n    ^xe-2-64-lu'f-a-ţə''.\n    ^xe-2-64-lu'f-b-ţə''.\n    ^lo-a-b-babg-'iţpənn.\n!f.\n",
            _spoken_number(huge),
            None,
            None,
        )

    def test_fixed_name_and_a_nested_read(self) -> None:
        self._agree_source(
            "^ťe-f:\n    ^'u-3-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!f.\n",
            "4\n",
            None,
            None,
        )
        self._agree_source(
            "^ťe-outer:\n    ^xe-5-s-ţə''.\n    ^ťe-inner:\n        ^lo-s-1-babg-'iţpənn.\n    ^lo-inner-'iţpənn.\n!outer.\n",
            "6\n",
            None,
            None,
        )

    def test_number_only_locals_drop_the_operand_check(self) -> None:
        summed = (
            "^ťe-k-sum:\n"
            "    ^xe-0-s-ţə''.\n"
            "    ^xe-0-i-ţə''.\n"
            "    ^baxuφ-i-k-grmɒɣg:\n"
            "        ^xe-s-i-babg-s-ţə''.\n"
            "        ^xe-i-1-babg-i-ţə''.\n"
            "    ^lo-s-'iţpənn.\n"
            "!5-sum.\n"
        )
        py = compile_to_python(parse(summed))
        self.assertIn("(s + i)", py)
        self.assertIn("(i + 1)", py)
        self.assertIn("type(k) is int", py)
        self.assertNotIn("type(s)", py)
        self.assertNotIn("type(i)", py)
        self.assertNotIn("type(1)", py)
        self.assertNotIn("_add(", py)
        self.assertIn("_lt(", py)
        # A parameter, a call, a truth, a for-item, a 'u name, a handler
        # name, and a name a nested ability writes all keep the test.
        kept = compile_to_python(
            parse("^ťe-n-id:\n    ^lo-n-'iţpənn.\n^ťe-f:\n    ^xe-1-id-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!1-f.\n")
        )
        self.assertIn("type(", kept)
        self.assertIn("_add(", kept)
        texted = compile_to_python(
            parse("^ťe-n-f:\n    ^xe-2-s-ţə''.\n    ^ba-n:\n        ^xe-\"a\"-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!0-f.\n")
        )
        self.assertIn("type(s) is int", texted)
        self.assertIn("_add(", texted)
        fixed = compile_to_python(parse("^ťe-f:\n    ^'u-3-s-ţə''.\n    ^lo-s-1-babg-'iţpənn.\n!f.\n"))
        self.assertIn("_add(", fixed)
        item = compile_to_python(parse("^ťe-f:\n    ^aχəw'-i-dl-4-ronɣ:\n        ^xe-i-1-babg.\n!f.\n"))
        self.assertIn("type(", item)
        self.assertIn("_add(", item)
        handler = compile_to_python(
            parse(
                "^ťe-f:\n"
                "    ^baqilx:\n"
                "        ^xe-1-0-χɬkevk.\n"
                "    ^qit:\n"
                "        ^xe-2-s-ţə''.\n"
                "    ^lo-s-1-babg-'iţpənn.\n"
                "!f.\n"
            )
        )
        self.assertIn("_add(", handler)
        nested = compile_to_python(
            parse(
                "^ťe-outer:\n"
                "    ^xe-1-s-ţə''.\n"
                "    ^ťe-inner:\n"
                "        ^xe-\"a\"-s-ţə''.\n"
                "    ^xe-inner.\n"
                "    ^lo-s-1-babg-'iţpənn.\n"
                "!outer.\n"
            )
        )
        self.assertIn("_add(", nested)
        session = compile_to_python(parse(summed), persist=True)
        self.assertIn("_add(", session)

    def test_handler_name_and_nested_write_stay_checked(self) -> None:
        self._agree_source(
            "^ťe-f:\n"
            "    ^baqilx:\n"
            "        ^xe-1-0-χɬkevk.\n"
            "    ^qit:\n"
            "        ^xe-2-s-ţə''.\n"
            "    ^lo-s-1-babg-'iţpənn.\n"
            "!f.\n",
            "3\n",
            None,
            None,
        )
        self._agree_source(
            "^ťe-outer:\n"
            "    ^xe-1-s-ţə''.\n"
            "    ^ťe-inner:\n"
            "        ^xe-\"a\"-s-ţə''.\n"
            "    ^xe-inner.\n"
            "    ^lo-s-1-babg-'iţpənn.\n"
            "!outer.\n",
            "",
            "cannot add rukx (text) and asərθ (number)",
            6,
        )

    def test_number_only_division_and_power_keep_their_faults(self) -> None:
        self._agree_source(
            "^ťe-f:\n    ^xe-8-a-ţə''.\n    ^xe-2-b-ţə''.\n    ^lo-a-b-χɬkevk-'iţpənn.\n!f.\n",
            "4\n",
            None,
            None,
        )
        self._agree_source(
            "^ťe-f:\n    ^xe-8-a-ţə''.\n    ^xe-0-b-ţə''.\n    ^lo-a-b-χɬkevk-'iţpənn.\n!f.\n",
            "",
            "nothing can be distributed into zero parts",
            4,
        )
        self._agree_source(
            "^ťe-f:\n    ^xe-2-a-ţə''.\n    ^xe-əx1-b-ţə''.\n    ^lo-a-b-lu'f-'iţpənn.\n!f.\n",
            "",
            "lu'f (energize) cannot raise to a negative power",
            4,
        )

    def test_ordering_a_text_local_still_faults(self) -> None:
        self._agree_source(
            "^ťe-f:\n    ^xe-\"a\"-s-ţə''.\n    ^lo-s-1-grmɒɣg-'iţpənn.\n!f.\n",
            "",
            "'grmɒɣg' cannot order rukx (text) and asərθ (number)",
            3,
        )

    def test_persistent_session_uses_the_repl_path(self) -> None:
        # The same names as the number-only loop, then a later sentence that
        # stores text in ``s`` and adds it. Both go through Repl, which is a
        # persistent interpreter. The formatted fault matches, including the
        # ability chain.
        lines = [
            "^ťe-k-sum:",
            "    ^xe-0-s-ţə''.",
            "    ^xe-0-i-ţə''.",
            "    ^baxuφ-i-k-grmɒɣg:",
            "        ^xe-s-i-babg-s-ţə''.",
            "        ^xe-i-1-babg-i-ţə''.",
            "    ^lo-s-'iţpənn.",
            "",
            "!5-sum.",
            "^xe-\"a\"-s-ţə''.",
            "!5-sum.",
            "^xe-1-s-ţə''.",
            "^ťe-f:",
            "    ^lo-s-1-babg-'iţpənn.",
            "",
            "!f.",
            "^xe-\"z\"-s-ţə''.",
            "!f.",
            ".quit",
        ]
        compiled = _repl(lines, treewalk=False)
        walked = _repl(lines, treewalk=True)
        self.assertEqual(compiled, walked)
        self.assertIn("0a\n", compiled)
        self.assertIn("cannot add rukx (text) and asərθ (number)", compiled)
        self.assertIn("(line 2)", compiled)

    def test_dominating_check_drops_later_parameter_tests(self) -> None:
        source = _FIB + "!0-fib.\n!1-fib.\n!6-fib.\n"
        py = compile_to_python(parse(source))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertNotIn("_sub(n,", py)
        self.assertIn("(n - 1)", py)
        self.assertIn("(n - 2)", py)
        self.assertIn("_lt(", py)
        self._agree_source(source, "0\n1\n8\n", None, None)
        bench = "^ťe-n-fib:\n    ^ba-n-ķu-grmɒɣg:lo-n-'iţpənn.\n    ^lo-n-'ii-mɒɣg-fib-n-ķu-mɒɣg-fib-babg-'iţpənn.\n!6-fib.\n"
        bench_py = compile_to_python(parse(bench))
        self.assertEqual(bench_py.count("type(n) is int"), 1, bench_py)
        self.assertNotIn("_sub(n,", bench_py)
        self._agree_source(bench, "8\n", None, None)

    def test_each_number_fact_drops_the_later_check(self) -> None:
        # The later use is ``n + 1``. A fact leaves one ``type(n) is int`` on
        # the establishing operation, except ``ronɣ``, whose helper is the check.
        # ``n * 2`` draws no fact: only the right object is a number.
        cases = (
            ("^xe-n-1-mɒɣg.", "!5-f.", 6, 1),
            ("^xe-n-2-χɬkevk.", "!8-f.", 9, 1),
            ("^xe-n-2-geft.", "!5-f.", 6, 1),
            ("^xe-n-2-lu'f.", "!3-f.", 4, 1),
            ("^xe-n-ķus'ər.", "!3-f.", 4, 1),
            ("^xe-n-əxķus'ər.", "!5-f.", 6, 1),
            ("^xe-n-2-grmɒɣg.", "!1-f.", 2, 1),
            ("^xe-n-2-korxgr.", "!4-f.", 5, 1),
            ("^xe-n-1-babg.", "!5-f.", 6, 1),
            ("^xe-2-n-tøwp.", "!4-f.", 5, 1),
            ("^xe-n-ronɣ.", "!3-f.", 4, 0),
            ("^xe-n-2-tøwp.", "!3-f.", 4, 2),
        )
        for setup, call, result, guards in cases:
            source = f"^ťe-n-f:\n    {setup}\n    ^lo-n-1-babg-'iţpənn.\n{call}\n"
            with self.subTest(setup=setup):
                py = compile_to_python(parse(source))
                self.assertEqual(py.count("type(n) is int"), guards, py)
                self._agree_source(source, _spoken_number(result), None, None)
        both = "^ťe-a-b-f:\n    ^xe-a-b-mɒɣg.\n    ^lo-a-b-babg-'iţpənn.\n!6-1-f.\n"
        py = compile_to_python(parse(both))
        self.assertEqual(py.count("type(a) is int"), 1, py)
        self.assertEqual(py.count("type(b) is int"), 1, py)
        self._agree_source(both, "7\n", None, None)
        ordered = "^ťe-a-b-f:\n    ^xe-a-1-mɒɣg.\n    ^xe-a-b-grmɒɣg.\n    ^lo-b-1-babg-'iţpənn.\n!3-4-f.\n"
        py = compile_to_python(parse(ordered))
        self.assertEqual(py.count("type(a) is int"), 1, py)
        self.assertEqual(py.count("type(b) is int"), 1, py)
        self._agree_source(ordered, "5\n", None, None)
        known_local = "^ťe-n-f:\n    ^xe-1-s-ţə''.\n    ^xe-s-n-grmɒɣg.\n    ^lo-n-1-babg-'iţpənn.\n!4-f.\n"
        py = compile_to_python(parse(known_local))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self._agree_source(known_local, "5\n", None, None)
        same = "^ťe-n-f:\n    ^lo-n-1-mɒɣg-n-2-mɒɣg-babg-'iţpənn.\n!5-f.\n"
        py = compile_to_python(parse(same))
        self.assertIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 2,", py)
        self._agree_source(same, "7\n", None, None)

    def test_first_dominating_check_still_names_the_bad_value(self) -> None:
        kinds = (
            ('"ab"', _TEXT),
            ("əxbytp", _TRUTH),
            ("0-ťewn", _LIST),
            ("0-tekt", _BOOK),
            ("əixiww", _VOID),
        )
        for value, kind in kinds:
            source = _FIB + f"!{value}-fib.\n"
            message = f"'grmɒɣg' cannot order {kind} and {_NUM}"
            with self.subTest(value=value):
                self._agree_source(source, "", message, _line(source, "^ba-n-2-grmɒɣg"))

    def test_a_fact_inside_one_block_does_not_escape(self) -> None:
        branch = (
            "^ťe-n-f:\n"
            "    ^ba-0:\n"
            "        ^xe-n-0-mɒɣg.\n"
            "        ^xe-n-1-mɒɣg.\n"
            "    ^qit:\n"
            "        ^lo-n-3-mɒɣg-'iţpənn.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(branch + "!5-f.\n"))
        self.assertNotIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 3,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(branch + "!5-f.\n", "2\n", None, None)
        self._agree_source(branch + '!"a"-f.\n', "", _need("mɒɣg", _TEXT), _line(branch, "^lo-n-3-mɒɣg"))
        loop = (
            "^ťe-n-f:\n"
            "    ^xe-1-i-ţə''.\n"
            "    ^baxuφ-i:\n"
            "        ^xe-n-0-mɒɣg.\n"
            "        ^xe-n-1-mɒɣg.\n"
            "        ^xe-0-i-ţə''.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(loop + "!5-f.\n"))
        self.assertNotIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 0,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(loop + "!5-f.\n", "1\n", None, None)
        skipped = "^ťe-n-f:\n    ^xe-0-i-ţə''.\n    ^baxuφ-i:\n        ^xe-n-0-mɒɣg.\n    ^lo-n-1-mɒɣg-'iţpənn.\n"
        self._agree_source(skipped + '!"a"-f.\n', "", _need("mɒɣg", _TEXT), _line(skipped, "^lo-n-1-mɒɣg"))
        tried = (
            "^ťe-n-f:\n"
            "    ^baqilx:\n"
            "        ^xe-n-0-mɒɣg.\n"
            "        ^xe-n-1-mɒɣg.\n"
            "    ^qit:\n"
            "        ^lo-n-3-mɒɣg-'iţpənn.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(tried + "!5-f.\n"))
        self.assertNotIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 3,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(tried + "!5-f.\n", "1\n", None, None)
        self._agree_source(tried + '!"a"-f.\n', "", _need("mɒɣg", _TEXT), _line(tried, "^lo-n-3-mɒɣg"))
        handler = (
            "^ťe-n-f:\n"
            "    ^baqilx:\n"
            "        ^xe-1-0-χɬkevk.\n"
            "    ^qit:\n"
            "        ^xe-n-0-mɒɣg.\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(handler + "!5-f.\n"))
        self.assertNotIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 0,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(handler + "!5-f.\n", "4\n", None, None)
        self._agree_source(handler + '!"a"-f.\n', "", _need("mɒɣg", _TEXT), _line(handler, "^xe-n-0-mɒɣg"))
        before = (
            "^ťe-n-f:\n    ^xe-n-2-grmɒɣg.\n    ^baqilx:\n        ^xe-1-0-χɬkevk.\n    ^qit:\n        ^lo-n-1-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(before + "!4-f.\n"))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertNotIn("_sub(", py)
        self._agree_source(before + "!4-f.\n", "3\n", None, None)
        self._agree_source(
            before + '!"a"-f.\n',
            "",
            f"'grmɒɣg' cannot order {_TEXT} and {_NUM}",
            _line(before, "^xe-n-2-grmɒɣg"),
        )

    def test_a_condition_fact_covers_both_branches_and_the_loop(self) -> None:
        branched = (
            "^ťe-n-f:\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^xe-n-1-mɒɣg.\n"
            "    ^qit:\n"
            "        ^xe-n-3-mɒɣg.\n"
            "    ^lo-n-4-babg-'iţpənn.\n"
        )
        py = compile_to_python(parse(branched + "!1-f.\n"))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertNotIn("_sub(", py)
        self.assertNotIn("_add(n,", py)
        self._agree_source(branched + "!1-f.\n", "5\n", None, None)
        self._agree_source(branched + "!5-f.\n", "9\n", None, None)
        self._agree_source(
            branched + '!"a"-f.\n',
            "",
            f"'grmɒɣg' cannot order {_TEXT} and {_NUM}",
            _line(branched, "^ba-n-2-grmɒɣg"),
        )
        loop = "^ťe-n-f:\n    ^baxuφ-n-2-grmɒɣg:\n        ^lo-n-1-mɒɣg-'iţpənn.\n    ^lo-n-4-babg-'iţpənn.\n"
        py = compile_to_python(parse(loop + "!5-f.\n"))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertNotIn("_sub(n,", py)
        self.assertNotIn("_add(n,", py)
        self._agree_source(loop + "!1-f.\n", "0\n", None, None)
        self._agree_source(loop + "!5-f.\n", "9\n", None, None)
        walked = "^ťe-n-f:\n    ^aχəw'-i-dl-n-ronɣ:\n        ^xe-i-0-babg.\n    ^lo-n-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(walked + "!3-f.\n"))
        self.assertNotIn("type(n) is int", py)
        self.assertIn("(n + 1)", py)
        self.assertIn("_range(", py)
        self._agree_source(walked + "!3-f.\n", "4\n", None, None)
        self._agree_source(walked + '!"a"-f.\n', "", _need("ronɣ", _TEXT), _line(walked, "^aχəw'"))

    def test_a_reassigned_parameter_keeps_every_test(self) -> None:
        plain = (
            "^ťe-n-f:\n    ^ba-n-2-grmɒɣg:\n        ^lo-n-1-mɒɣg-'iţpənn.\n    ^xe-\"a\"-n-ţə''.\n    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(plain + "!1-f.\n"))
        self.assertIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(plain + "!1-f.\n", "0\n", None, None)
        self._agree_source(plain + "!5-f.\n", "", _need("mɒɣg", _TEXT), _line(plain, "^lo-n-4-mɒɣg"))
        handled = (
            "^ťe-n-f:\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            "    ^baqilx:\n"
            "        ^xe-1-0-χɬkevk.\n"
            "    ^qit:\n"
            "        ^xe-\"a\"-n-ţə''.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(handled + "!1-f.\n"))
        self.assertIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(handled + "!1-f.\n", "0\n", None, None)
        self._agree_source(handled + "!5-f.\n", "", _need("mɒɣg", _TEXT), _line(handled, "^lo-n-4-mɒɣg"))
        walked = (
            "^ťe-n-f:\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            '    ^aχəw\'-n-dl-"ab":\n'
            "        ^xe-0.\n"
            "    ^lo-n-4-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(walked + "!1-f.\n"))
        self.assertIn("_sub(n, 1,", py)
        self.assertIn("_sub(n, 4,", py)
        self._agree_source(walked + "!1-f.\n", "0\n", None, None)
        self._agree_source(walked + "!5-f.\n", "", _need("mɒɣg", _TEXT), _line(walked, "^lo-n-4-mɒɣg"))
        asked = "^ťe-n-f:\n    ^ba-n-2-grmɒɣg:\n        ^lo-n-1-mɒɣg-'iţpənn.\n    ?n.\n"
        py = compile_to_python(parse(asked + "!1-f.\n"))
        self.assertIn("_sub(n, 1,", py)
        self._agree_source(asked + "!1-f.\n", "0\n", None, None)

    def test_a_captured_parameter_and_a_past_read_keep_their_tests(self) -> None:
        written = (
            "^ťe-n-f:\n"
            "    ^ťe-inner:\n"
            "        ^xe-\"a\"-n-ţə''.\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            "    ^xe-inner.\n"
            "    ^lo-n-4-babg-'iţpənn.\n"
        )
        py = compile_to_python(parse(written + "!5-f.\n"))
        self.assertIn("_sub(n, 1,", py)
        self.assertIn("_add(n, 4,", py)
        self._agree_source(written + "!1-f.\n", "0\n", None, None)
        self._agree_source(written + "!5-f.\n", "", f"cannot add {_TEXT} and {_NUM}", _line(written, "^lo-n-4-babg"))
        past = (
            "^ťe-n-outer:\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^lo-n-'iţpənn.\n"
            "    ^ťe-inner:\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            "        ^'u-7-n-ţə''.\n"
            "    ^lo-n-1-babg-'iţpənn.\n"
        )
        py = compile_to_python(parse(past + "!4-outer.\n"))
        self.assertIn("_sub(", py)
        self.assertIn("_add(n, 1,", py)
        self._agree_source(past + "!4-outer.\n", "5\n", None, None)
        shadow = (
            "^ťe-n-outer:\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^xe-0.\n"
            "    ^ťe-n-inner:\n"
            "        ^lo-n-1-mɒɣg-'iţpənn.\n"
            '    ^lo-"a"-inner-\'iţpənn.\n'
        )
        py = compile_to_python(parse(shadow + "!1-outer.\n"))
        self.assertIn("_sub(", py)
        self._agree_source(shadow + "!1-outer.\n", "", _need("mɒɣg", _TEXT), _line(shadow, "^lo-n-1-mɒɣg"))
        untouched = (
            "^ťe-n-f:\n"
            "    ^ťe-g:\n"
            "        ^lo-1-'iţpənn.\n"
            "    ^ba-n-2-grmɒɣg:\n"
            "        ^lo-n-'iţpənn.\n"
            "    ^lo-n-1-mɒɣg-'iţpənn.\n"
        )
        py = compile_to_python(parse(untouched + "!4-f.\n"))
        self.assertNotIn("_sub(n,", py)
        self._agree_source(untouched + "!4-f.\n", "3\n", None, None)

    def test_add_and_times_draw_no_fact_without_a_proven_partner(self) -> None:
        added = "^ťe-a-b-f:\n    ^xe-a-b-babg.\n    ^lo-a-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(added + '!"a"-"b"-f.\n'))
        self.assertEqual(py.count("type(a) is int"), 2, py)
        self.assertEqual(py.count("type(b) is int"), 1, py)
        self._agree_source(added + '!"a"-"b"-f.\n', "", f"cannot add {_TEXT} and {_NUM}", _line(added, "^lo-a-1-babg"))
        self._agree_source(
            added + "!1-1-ťewn-2-1-ťewn-f.\n",
            "",
            f"cannot add {_LIST} and {_NUM}",
            _line(added, "^lo-a-1-babg"),
        )
        joined = "^ťe-a-b-f:\n    ^lo-a-b-babg-'iţpənn.\n"
        self._agree_source(joined + '!"a"-"b"-f.\n', "ab\n", None, None)
        self._agree_source(joined + "!1-1-ťewn-2-1-ťewn-f.\n", "1-2-2-ťewn\n", None, None)
        repeated = "^ťe-a-n-f:\n    ^xe-n-0-mɒɣg.\n    ^lo-a-n-tøwp-'iţpənn.\n"
        py = compile_to_python(parse(repeated + '!"ab"-2-f.\n'))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertIn("type(a) is int", py)
        self._agree_source(repeated + '!"ab"-2-f.\n', "abab\n", None, None)
        self._agree_source(repeated + "!1-1-ťewn-2-f.\n", "1-1-2-ťewn\n", None, None)
        self._agree_source(repeated + "!3-4-f.\n", "0c\n", None, None)
        self._agree_source(
            repeated + "!əxbytp-2-f.\n",
            "",
            f"cannot multiply {_TRUTH} and {_NUM}",
            _line(repeated, "^lo-a-n-tøwp"),
        )
        later = "^ťe-a-n-f:\n    ^xe-n-0-mɒɣg.\n    ^xe-a-n-tøwp.\n    ^lo-a-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(later + '!"z"-2-f.\n'))
        self.assertEqual(py.count("type(a) is int"), 2, py)
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self._agree_source(later + '!"z"-2-f.\n', "", f"cannot add {_TEXT} and {_NUM}", _line(later, "^lo-a-1-babg"))
        proven_left = "^ťe-a-b-f:\n    ^xe-a-0-mɒɣg.\n    ^xe-a-b-tøwp.\n    ^lo-b-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(proven_left + "!3-4-f.\n"))
        self.assertEqual(py.count("type(a) is int"), 1, py)
        self.assertEqual(py.count("type(b) is int"), 1, py)
        self._agree_source(proven_left + "!3-4-f.\n", "5\n", None, None)

    def test_an_assert_message_does_not_prove_the_parameter(self) -> None:
        # The message is ``n - 1``. The condition is a truth value, so it
        # proves nothing about n. The later use keeps its kind test.
        source = "^ťe-n-f:\n    ^ǩaπa-əxbytp,n-1-mɒɣg.\n    ^lo-n-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(source))
        self.assertEqual(py.count("type(n) is int"), 2, py)
        self.assertIn("_add(n, 1,", py)

    def test_an_assert_condition_proves_the_parameter(self) -> None:
        # The condition compares n with a number, so the later use loses its test.
        source = "^ťe-n-f:\n    ^ǩaπa-n-2-grmɒɣg.\n    ^lo-n-1-babg-'iţpənn.\n"
        py = compile_to_python(parse(source))
        self.assertEqual(py.count("type(n) is int"), 1, py)
        self.assertNotIn("_add(n,", py)
        self.assertIn("(n + 1)", py)

    def test_persistent_session_keeps_parameter_checks(self) -> None:
        session = compile_to_python(parse(_FIB + "!6-fib.\n"), persist=True)
        self.assertEqual(session.count("type(n) is int"), 3, session)
        self.assertIn("_sub(n, 1,", session)
        self.assertIn("_sub(n, 2,", session)
        lines = [
            "^ťe-n-fib:",
            "    ^ba-n-2-grmɒɣg:",
            "        ^lo-n-'iţpənn.",
            "    ^lo-n-1-mɒɣg-fib-n-2-mɒɣg-fib-babg-'iţpənn.",
            "",
            "!6-fib.",
            '!"ab"-fib.',
            ".quit",
        ]
        compiled = _repl(lines, treewalk=False)
        walked = _repl(lines, treewalk=True)
        self.assertEqual(compiled, walked)
        self.assertIn("8\n", compiled)
        self.assertIn(f"'grmɒɣg' cannot order {_TEXT} and {_NUM}", compiled)

    def _agree_source(self, source: str, stdout: str, message: str | None, line: int | None) -> None:
        compiled, walked = run_both(source)
        self.assertEqual(compiled, walked, source)
        got_out, fault = compiled
        self.assertEqual(got_out, stdout, source)
        if message is None:
            self.assertIsNone(fault, source)
            return
        self.assertIsNotNone(fault, source)
        assert fault is not None
        self.assertEqual(fault[0], "RuntimeFault", source)
        self.assertEqual(fault[1], message, source)
        self.assertEqual(fault[2], line, source)


def _repl(lines: list[str], *, treewalk: bool) -> str:
    out = io.StringIO()
    repl = Repl(stdout=out, intro=False)
    repl.interp._treewalk = treewalk
    repl.run(lines)
    return out.getvalue()
