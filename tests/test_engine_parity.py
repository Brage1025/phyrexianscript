"""The compiled engine and the tree-walker must agree.

``run_both`` runs one source on each engine. A Phyrexian fault is
``(class name, message, line, hint)``. Any other Python exception is
``"PYTHON:"`` plus the exception name. ``assertParity`` fails when
those results differ.
"""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from phyx.errors import PhyrexianError, format_error
from phyx.interpreter import Interpreter
from phyx.parser import parse
from phyx.vertical import from_vertical

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
PHYX_TESTS = ROOT / "tests" / "phyx"
SOURCE_SUFFIXES = {".phyx", ".vphyx"}


def _run_one(source, *, treewalk, argv=None, stdin="", base_dir=None, persistent=False):
    """Run ``source`` on one engine. Return ``(stdout, fault)``."""
    out = io.StringIO()
    fault = None
    try:
        program = parse(source, base_dir=base_dir)
        Interpreter(
            stdout=out,
            stdin=io.StringIO(stdin),
            argv=argv,
            base_dir=base_dir,
            persistent=persistent,
            treewalk=treewalk,
        ).run(program)
    except PhyrexianError as err:
        fault = (type(err).__name__, err.message, err.line, err.hint)
    except KeyboardInterrupt:
        raise
    except BaseException as err:
        fault = "PYTHON:" + type(err).__name__
    return (out.getvalue(), fault)


def run_both(source, argv=None, stdin="", base_dir=None, persistent=False):
    """Run ``source`` on the compiled engine and the tree-walker."""
    compiled = _run_one(
        source,
        treewalk=False,
        argv=argv,
        stdin=stdin,
        base_dir=base_dir,
        persistent=persistent,
    )
    walked = _run_one(
        source,
        treewalk=True,
        argv=argv,
        stdin=stdin,
        base_dir=base_dir,
        persistent=persistent,
    )
    return compiled, walked


def _run_chunks(chunks, *, treewalk):
    """Run several programs on one persistent interpreter. Return ``(stdout, fault)``.

    A Phyrexian fault is ``(class name, message, line, hint, frames)``.
    """
    out = io.StringIO()
    fault = None
    interp = Interpreter(stdout=out, persistent=True, treewalk=treewalk)
    try:
        for source in chunks:
            program = parse(source, known_functions=interp.known_functions())
            interp.run(program)
    except PhyrexianError as err:
        fault = (type(err).__name__, err.message, err.line, err.hint, tuple(err.frames))
    except KeyboardInterrupt:
        raise
    except BaseException as err:
        fault = "PYTHON:" + type(err).__name__
    return (out.getvalue(), fault)


def _format_chunk_fault(chunks, *, treewalk):
    """Formatted fault from a persistent session, including the ability chain."""
    out = io.StringIO()
    interp = Interpreter(stdout=out, persistent=True, treewalk=treewalk)
    for source in chunks:
        program = parse(source, known_functions=interp.known_functions())
        try:
            interp.run(program)
        except PhyrexianError as err:
            return format_error(err, chunks[-1])
    raise AssertionError(f"expected a fault, got {out.getvalue()!r}")


def assertParity(source, argv=None, stdin="", base_dir=None, persistent=False):
    """Fail when the two engines disagree, printing both results."""
    compiled, walked = run_both(
        source,
        argv=argv,
        stdin=stdin,
        base_dir=base_dir,
        persistent=persistent,
    )
    if compiled != walked:
        raise AssertionError(f"compiled engine and tree-walker disagree\ncompiled: {compiled!r}\ntree-walker: {walked!r}")


def _load_source(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".vphyx":
        text = from_vertical(text)
    return text


def _example_files():
    found = []
    for path in sorted(EXAMPLES.iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if path.name.startswith("06_ask") or path.name.startswith("lib_"):
            continue
        found.append(path)
    return found


def _phyx_files():
    return sorted(PHYX_TESTS.glob("test_*.phyx"))


# Snippets. The tree-walker is the behaviour these pin.
BUG_A = """\
^ťe-a-b-dv:
    ^lo-a-b-χɬkevk-'iţpənn.
^baqilx:!"try",0-0-dv.
^qit:!"caught",dekp.
!"after".
"""

BUG_B = """\
^ťe-a-b-ad:
    ^lo-a-b-babg-'iţpənn.
^baqilx:!"try","x"-1-ad.
^qit:!"caught",dekp.
!"after".
"""

BUG_C = """\
^ťe-a-b-pw:
    ^lo-a-b-lu'f-'iţpənn.
!2-əx1-pw.
"""

BUG_D = """\
^ťe-a-b-ad:
    ^lo-a-b-babg-'iţpənn.
!əxbytp-1-ad.
"""

BUG_E = """\
^ťe-bump:
    ^y-1-babg-y-ţə''.
^0-y-ţə''.
^xe-bump.
^xe-bump.
!"y =",y.
"""

BUG_F = """\
^ťe-setit:
    ^1-y-ţə''.
^0-y-ţə''.
^xe-setit.
!"y =",y.
"""

BUG_H = """\
!əx2-2-lu'f.
"""

BUG_H_ABILITY = """\
^ťe-pw:
    ^lo-əx2-2-lu'f-'iţpənn.
!pw.
"""

BUG_I = """\
^0-y-ţə''.
^ťe-bump:
    ^y-1-babg-y-ţə''.
    ^lo-y-'iţpənn.
^ťe-go:
    ^lo-y-bump-babg-'iţpənn.
!go.
"""

BUG_I_MODULE = """\
^0-y-ţə''.
^ťe-bump:
    ^y-1-babg-y-ţə''.
    ^lo-y-'iţpənn.
!y-bump-babg.
"""


def _bench_result(treewalk: bool):
    """Outcome of ``python -m phyx bench``. Timings are not compared."""
    env = os.environ.copy()
    env.pop("PHYX_TREEWALK", None)
    if treewalk:
        env["PHYX_TREEWALK"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-m", "phyx", "bench", "--size", "8", "--loops", "1000"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode == 0:
        return "ok"
    name = "Exception"
    for line in reversed((proc.stderr or "").splitlines()):
        text = line.strip()
        if not text or text.startswith("File ") or text.startswith("Traceback"):
            continue
        if ":" in text:
            name = text.split(":", 1)[0].strip()
            break
    return "PYTHON:" + name


class EngineParityTests(unittest.TestCase):
    def _parity_file(self, path: Path):
        source = _load_source(path)
        with tempfile.TemporaryDirectory() as directory:
            assertParity(source, base_dir=directory)


def _add_file_test(prefix, path: Path):
    def test(self, path=path):
        self._parity_file(path)

    test.__name__ = f"test_{prefix}_{path.stem}"
    setattr(EngineParityTests, test.__name__, test)


for _path in _example_files():
    _add_file_test("example", _path)

for _path in _phyx_files():
    _add_file_test("phyx", _path)


class EngineBugTests(unittest.TestCase):
    def test_bug_a_pure_divide_by_zero_is_catchable(self):
        self.assertEqual(
            run_both(BUG_A)[1],
            ("caught nothing can be distributed into zero parts\nafter\n", None),
        )
        assertParity(BUG_A)
        uncaught = "^ťe-a-b-dv:\n    ^lo-a-b-χɬkevk-'iţpənn.\n!0-0-dv.\n"
        hint = "χɬkevk is floor division; the second object is the number of parts and cannot be 0"
        self.assertEqual(
            run_both(uncaught)[1],
            ("", ("RuntimeFault", "nothing can be distributed into zero parts", 2, hint)),
        )
        assertParity(uncaught)

    def test_bug_b_pure_type_error_is_catchable(self):
        self.assertEqual(
            run_both(BUG_B)[1],
            ("caught cannot add rukx (text) and asərθ (number)\nafter\n", None),
        )
        assertParity(BUG_B)

    def test_bug_c_negative_power_is_a_fault(self):
        self.assertEqual(
            run_both(BUG_C)[1],
            ("", ("RuntimeFault", "lu'f (energize) cannot raise to a negative power", 2, None)),
        )
        assertParity(BUG_C)

    def test_bug_d_truth_is_not_a_number(self):
        self.assertEqual(
            run_both(BUG_D)[1],
            (
                "",
                (
                    "RuntimeFault",
                    "cannot add wija'x (truth) and asərθ (number)",
                    2,
                    "babg adds two numbers, two texts, or two lists",
                ),
            ),
        )
        assertParity(BUG_D)

    def test_pure_operators_match_on_the_other_faults(self):
        cases = [
            (
                '^ťe-a-b-op:\n    ^lo-a-b-mɒɣg-\'iţpənn.\n!"x"-1-op.\n',
                ("", ("RuntimeFault", "'mɒɣg' needs a number, got rukx (text)", 2, None)),
            ),
            (
                '^ťe-a-b-op:\n    ^lo-a-b-mɒɣg-\'iţpənn.\n!1-"x"-op.\n',
                ("", ("RuntimeFault", "'mɒɣg' needs a number, got rukx (text)", 2, None)),
            ),
            (
                "^ťe-a-b-op:\n    ^lo-a-b-geft-'iţpənn.\n!1-0-op.\n",
                ("", ("RuntimeFault", "nothing remains when dividing by zero", 2, None)),
            ),
            (
                "^ťe-a-h:\n    ^lo-a-əxķus'ər-'iţpənn.\n!əxbytp-h.\n",
                ("", ("RuntimeFault", "'əxķus'ər' needs a number, got wija'x (truth)", 2, None)),
            ),
            (
                "^ťe-a-b-pw:\n    ^lo-a-b-lu'f-'iţpənn.\n!2-2711-pw.\n",
                ("", ("RuntimeFault", "lu'f (energize): the exponent is too great", 2, None)),
            ),
            (
                '^ťe-a-b-m:\n    ^lo-a-b-tøwp-\'iţpənn.\n!3-"ab"-m.\n',
                ("", ("RuntimeFault", "cannot multiply asərθ (number) and rukx (text)", 2, None)),
            ),
            (
                '^ťe-a-b-m:\n    ^lo-a-b-tøwp-\'iţpənn.\n!"ab"-3-m.\n',
                ("ababab\n", None),
            ),
            (
                '^ťe-a-n:\n    ^lo-a-əx-\'iţpənn.\n!0-n.\n!""-n.\n',
                ("əxbytp\nəxbytp\n", None),
            ),
        ]
        for source, walked in cases:
            with self.subTest(source=source):
                self.assertEqual(run_both(source)[1], walked)
                assertParity(source)

    def test_condition_calls_an_ability_once_per_turn(self):
        source = (
            "^ťe-tick:\n"
            '    !"t".\n'
            "    ^lo-'ii-'iţpənn.\n"
            "^xe-0-i-ţə''.\n"
            "^baxuφ-i-tick-babg-3-grmɒɣg:\n"
            "    ^xe-i-1-babg-i-ţə''.\n"
        )
        self.assertEqual(run_both(source)[1], ("t\nt\nt\n", None))
        assertParity(source)

    def test_bug_h_negative_power_base(self):
        self.assertEqual(run_both(BUG_H)[1], ("4\n", None))
        assertParity(BUG_H)
        self.assertEqual(run_both(BUG_H_ABILITY)[1], ("4\n", None))
        assertParity(BUG_H_ABILITY)

    def test_bug_i_operands_left_to_right(self):
        self.assertEqual(run_both(BUG_I)[1], ("1\n", None))
        assertParity(BUG_I)

    def test_bug_i_module_operands_left_to_right(self):
        self.assertEqual(run_both(BUG_I_MODULE)[1], ("1\n", None))
        assertParity(BUG_I_MODULE)

    def test_bug_e_ability_rebinds_later_global(self):
        self.assertEqual(run_both(BUG_E)[1], ("y = 2\n", None))
        assertParity(BUG_E)

    def test_bug_f_ability_changes_later_global(self):
        self.assertEqual(run_both(BUG_F)[1], ("y = 1\n", None))
        assertParity(BUG_F)

    def test_scope_module_name_assigned_before_the_ability(self):
        source = "^0-y-ţə''.\n^ťe-bump:\n    ^y-1-babg-y-ţə''.\n^xe-bump.\n!\"y =\",y.\n"
        self.assertEqual(run_both(source)[1], ("y = 1\n", None))
        assertParity(source)

    def test_scope_nested_ability_rebinds_the_outer_ability(self):
        source = (
            "^ťe-outer:\n"
            "    ^ťe-inner:\n"
            "        ^y-1-babg-y-ţə''.\n"
            "    ^0-y-ţə''.\n"
            "    ^xe-inner.\n"
            "    ^lo-y-'iţpənn.\n"
            "!outer.\n"
        )
        self.assertEqual(run_both(source)[1], ("1\n", None))
        assertParity(source)

    def test_scope_loop_variable_is_rebound(self):
        source = "^ťe-bump:\n    ^i-1-babg-i-ţə''.\n^1-2-2-ťewn-xs-ţə''.\n^aχəw'-i-dl-xs:\n    ^xe-bump.\n!\"i =\",i.\n"
        self.assertEqual(run_both(source)[1], ("i = 3\n", None))
        assertParity(source)

    def test_scope_question_target_is_rebound(self):
        source = '^ťe-setit:\n    ^"z"-ans-ţə\'\'.\n?"q "-ans.\n^xe-setit.\n!ans.\n'
        self.assertEqual(run_both(source, stdin="hi\n")[1], ("q z\n", None))
        assertParity(source, stdin="hi\n")

    def test_scope_blame_name_is_rebound_in_the_handler(self):
        source = (
            "^ťe-outer:\n"
            "    ^baqilx:\n"
            '        ^xe-"yes"-ɬšeɴazv.\n'
            "    ^qit:\n"
            "        ^ťe-inner:\n"
            "            ^\"no\"-dekp-ţə''.\n"
            "        ^xe-inner.\n"
            "        ^lo-dekp-'iţpənn.\n"
            "!outer.\n"
        )
        self.assertEqual(run_both(source)[1], ("no\n", None))
        assertParity(source)

    def test_scope_persistent_program_rebinds_the_module_name(self):
        self.assertEqual(run_both(BUG_E, persistent=True)[1], ("y = 2\n", None))
        assertParity(BUG_E, persistent=True)
        self.assertEqual(run_both(BUG_F, persistent=True)[1], ("y = 1\n", None))
        assertParity(BUG_F, persistent=True)

    def test_scope_persistent_sentences_share_the_binding(self):
        chunks = (
            "^0-y-ţə''.\n",
            "^ťe-bump:\n    ^y-1-babg-y-ţə''.\n",
            "^xe-bump.\n^xe-bump.\n!y.\n",
        )
        compiled = _run_chunks(chunks, treewalk=False)
        walked = _run_chunks(chunks, treewalk=True)
        self.assertEqual(walked, ("2\n", None))
        self.assertEqual(compiled, walked)

    def test_scope_name_assigned_inside_ba_is_the_module_binding(self):
        source = "^ťe-setit:\n    ^1-y-ţə''.\n^ba-əxbytp:\n    ^0-y-ţə''.\n^xe-setit.\n!\"y =\",y.\n"
        self.assertEqual(run_both(source)[1], ("y = 1\n", None))
        assertParity(source)

    def test_scope_skipped_assignment_does_not_bind(self):
        source = "^ťe-setit:\n    ^1-y-ţə''.\n^ba-bytp:\n    ^0-y-ţə''.\n^xe-setit.\n!\"y =\",y.\n"
        walked = run_both(source)[1]
        self.assertEqual(walked[0], "")
        self.assertEqual(walked[1][0], "RuntimeFault")
        self.assertIn("unknown word 'y'", walked[1][1])
        assertParity(source)

    def test_scope_fresh_local_does_not_escape_the_ability(self):
        source = "^ťe-f:\n    ^1-z-ţə''.\n    ^lo-z-'iţpənn.\n!f.\n!z.\n"
        walked = run_both(source)[1]
        self.assertEqual(walked[0], "1\n")
        self.assertEqual(walked[1][0], "RuntimeFault")
        self.assertIn("unknown word 'z'", walked[1][1])
        assertParity(source)

    def test_scope_parameter_is_not_the_outer_name(self):
        source = "^ťe-y-f:\n    ^y-1-babg-y-ţə''.\n    ^lo-y-'iţpənn.\n^7-y-ţə''.\n!3-f.\n!y.\n"
        self.assertEqual(run_both(source)[1], ("4\n7\n", None))
        assertParity(source)

    def test_scope_while_name_assigned_after_the_ability(self):
        source = "^ťe-bump:\n    ^n-1-babg-n-ţə''.\n^0-n-ţə''.\n^baxuφ-n-3-grmɒɣg:\n    ^xe-bump.\n!n.\n"
        self.assertEqual(run_both(source)[1], ("3\n", None))
        assertParity(source)

    def test_scope_loop_inside_an_ability(self):
        source = (
            "^ťe-f:\n"
            "    ^1-2-2-ťewn-xs-ţə''.\n"
            "    ^ťe-bump:\n"
            "        ^i-1-babg-i-ţə''.\n"
            "    ^aχəw'-i-dl-xs:\n"
            "        ^xe-bump.\n"
            "    ^lo-i-'iţpənn.\n"
            "!f.\n"
        )
        self.assertEqual(run_both(source)[1], ("3\n", None))
        assertParity(source)

    def test_handler_shares_the_enclosing_scope(self):
        # dekp is bound in the running scope and stays bound after qit.
        source = '^baqilx:\n    ^xe-"yes"-ɬšeɴazv.\n^qit:\n    !dekp.\n!dekp.\n'
        self.assertEqual(run_both(source)[1], ("yes\nyes\n", None))
        assertParity(source)

    def test_handler_name_stays_bound(self):
        source = "^baqilx:\n    ^xe-\"yes\"-ɬšeɴazv.\n^qit:\n    ^1-x-ţə''.\n!x.\n"
        self.assertEqual(run_both(source)[1], ("1\n", None))
        assertParity(source)

    def test_ability_defined_before_the_handler_rebinds_dekp(self):
        source = '^ťe-f:\n    ^"no"-dekp-ţə\'\'.\n^baqilx:\n    ^xe-"yes"-ɬšeɴazv.\n^qit:\n    ^xe-f.\n    !dekp.\n'
        self.assertEqual(run_both(source)[1], ("no\n", None))
        assertParity(source)

    def test_handler_ability_stays_bound(self):
        source = '^baqilx:\n    ^xe-"yes"-ɬšeɴazv.\n^qit:\n    ^ťe-f:\n        ^lo-1-\'iţpənn.\n!f.\n'
        self.assertEqual(run_both(source)[1], ("1\n", None))
        assertParity(source)

    def test_const_in_an_ability_shadows_an_outer_name(self):
        source = "^0-y-ţə''.\n^ťe-f:\n    ^'u-1-y-ţə''.\n    ^lo-y-'iţpənn.\n!f.\n!y.\n"
        self.assertEqual(run_both(source)[1], ("1\n0\n", None))
        assertParity(source)

    def test_read_before_const_sees_the_outer_name(self):
        source = "^5-y-ţə''.\n^ťe-f:\n    !y.\n    ^'u-2-y-ţə''.\n^xe-f.\n!y.\n"
        self.assertEqual(run_both(source)[1], ("5\n5\n", None))
        assertParity(source)

    def test_plain_assign_before_const_rebinds_the_outer_name(self):
        source = "^5-y-ţə''.\n^ťe-f:\n    ^3-y-ţə''.\n    ^'u-2-y-ţə''.\n    !y.\n^xe-f.\n!y.\n"
        self.assertEqual(run_both(source)[1], ("2\n3\n", None))
        assertParity(source)

    def test_plain_assign_after_shadowing_const_is_a_fault(self):
        source = "^5-y-ţə''.\n^ťe-f:\n    ^'u-2-y-ţə''.\n    ^3-y-ţə''.\n^xe-f.\n"
        fault = (
            "RuntimeFault",
            "'y' was fixed in the past ('u) and cannot change",
            4,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_nested_read_of_a_shadowing_const(self):
        source = (
            "^1-y-ţə''.\n"
            "^ťe-outer:\n"
            "    ^'u-2-y-ţə''.\n"
            "    ^ťe-inner:\n"
            "        ^lo-y-'iţpənn.\n"
            "    ^lo-inner-'iţpənn.\n"
            "!outer.\n"
            "!y.\n"
        )
        self.assertEqual(run_both(source)[1], ("2\n1\n", None))
        assertParity(source)

    def test_nested_assign_of_a_shadowing_const_is_a_fault(self):
        source = "^1-y-ţə''.\n^ťe-outer:\n    ^'u-2-y-ţə''.\n    ^ťe-inner:\n        ^3-y-ţə''.\n    ^xe-inner.\n^xe-outer.\n"
        fault = (
            "RuntimeFault",
            "'y' was fixed in the past ('u) and cannot change",
            5,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_nested_assign_of_a_const_with_no_module_name_is_a_fault(self):
        source = "^ťe-outer:\n    ^'u-2-y-ţə''.\n    ^ťe-inner:\n        ^3-y-ţə''.\n    ^xe-inner.\n^xe-outer.\n"
        fault = (
            "RuntimeFault",
            "'y' was fixed in the past ('u) and cannot change",
            4,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_assign_before_an_outer_const_creates_a_local(self):
        source = (
            "^ťe-outer:\n"
            "    ^ťe-inner:\n"
            "        ^3-y-ţə''.\n"
            "        !y.\n"
            "    ^xe-inner.\n"
            "    ^'u-2-y-ţə''.\n"
            "    !y.\n"
            "^xe-outer.\n"
        )
        self.assertEqual(run_both(source)[1], ("3\n2\n", None))
        assertParity(source)

    def test_stop_in_an_ability_called_from_a_loop_is_grammar(self):
        source = "^ťe-f:\n    ^lo-lups.\n^aχəw'-x-dl-3-ronɣ:\n    ^xe-f.\n"
        fault = (
            "ParseError",
            "lups (stop) used outside of a loop",
            2,
            "lups leaves a baxuφ or aχəw'; write it inside that loop",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_plain_assignment_of_a_local_constant_is_a_fault(self):
        source = "^ťe-f:\n    ^'u-1-y-ţə''.\n    ^2-y-ţə''.\n    ^lo-y-'iţpənn.\n!f.\n"
        fault = (
            "RuntimeFault",
            "'y' was fixed in the past ('u) and cannot change",
            3,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_const_after_a_plain_assignment_in_an_ability_is_a_fault(self):
        source = "^ťe-f:\n    ^1-y-ţə''.\n    ^'u-2-y-ţə''.\n!f.\n"
        fault = (
            "RuntimeFault",
            "'y' already has a value here and cannot be fixed in the past ('u)",
            3,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_second_const_in_an_ability_is_a_fault(self):
        source = "^ťe-f:\n    ^'u-1-y-ţə''.\n    ^'u-2-y-ţə''.\n!f.\n"
        fault = (
            "RuntimeFault",
            "'y' already has a value here and cannot be fixed in the past ('u)",
            3,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_const_of_a_parameter_is_a_fault(self):
        source = "^ťe-y-f:\n    ^'u-1-y-ţə''.\n!3-f.\n"
        fault = (
            "RuntimeFault",
            "'y' already has a value here and cannot be fixed in the past ('u)",
            2,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_read_before_a_later_assignment_is_unknown(self):
        source = "^ťe-f:\n    !y.\n^xe-f.\n^3-y-ţə''.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'y'",
            2,
            "bind it first: ^xe-VALUE-y-ţə''.  Or run `python -m phyx words` for the lexicon.",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_read_before_assignment_at_module_level_is_unknown(self):
        source = "!y.\n^1-y-ţə''.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'y'",
            1,
            "bind it first: ^xe-VALUE-y-ţə''.  Or run `python -m phyx words` for the lexicon.",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_read_after_an_untaken_ba_is_unknown(self):
        source = "^ba-bytp:\n    ^1-y-ţə''.\n!y.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'y'",
            3,
            "bind it first: ^xe-VALUE-y-ţə''.  Or run `python -m phyx words` for the lexicon.",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_read_of_a_name_assigned_only_in_an_uncalled_ability_is_unknown(self):
        source = "^ťe-f:\n    ^1-y-ţə''.\n!y.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'y'",
            3,
            "bind it first: ^xe-VALUE-y-ţə''.  Or run `python -m phyx words` for the lexicon.",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_loop_item_after_an_empty_loop_is_unknown(self):
        source = "^aχəw'-i-dl-0-ťewn:\n    !i.\n!i.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'i'",
            3,
            "did you mean 'ķi'?  python -m phyx explain ķi",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_name_sentence_is_evaluated(self):
        source = "^xe-fbx.\n"
        fault = (
            "RuntimeFault",
            "unknown word 'fbx'",
            1,
            "bind it first: ^xe-VALUE-fbx-ţə''.  Or run `python -m phyx words` for the lexicon.",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_literal_sentence_is_evaluated(self):
        source = '^xe-1.\n!"after".\n'
        self.assertEqual(run_both(source)[1], ("after\n", None))
        assertParity(source)

    def test_name_sentence_inside_try_is_evaluated(self):
        source = '^baqilx:\n    ^xe-fbx.\n!"after".\n'
        self.assertEqual(run_both(source)[1], ("after\n", None))
        assertParity(source)

    def test_recursion_past_the_old_ceiling_agrees(self):
        # 400 is 1024 host calls, past CPython's default ceiling of 1000.
        source = "^ťe-n-cnt:\n    ^ba-n-0-grmɒɣg:lo-0-'iţpənn.\n    ^lo-n-1-mɒɣg-cnt-'iţpənn.\n!400-cnt.\n"
        self.assertEqual(run_both(source)[1], ("0\n", None))
        assertParity(source)

    def test_huge_text_repeat_is_a_fault(self):
        source = '!"x"-100000000000-tøwp-samk.\n'
        fault = (
            "RuntimeFault",
            "tøwp (times): the repetition is too great",
            1,
            "the maximum is 100000 items",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_text_repeat_stops_at_100000(self):
        over = '!"x"-100001-tøwp-samk.\n'
        fault = (
            "RuntimeFault",
            "tøwp (times): the repetition is too great",
            1,
            "the maximum is 100000 items",
        )
        self.assertEqual(run_both(over)[1], ("", fault))
        assertParity(over)
        at = '!"x"-100000-tøwp-samk.\n'
        self.assertEqual(run_both(at)[1], ("100000\n", None))
        assertParity(at)

    def test_empty_repeat_of_a_huge_count_is_empty(self):
        source = "!0-ťewn-100000000000-tøwp-samk.\n"
        self.assertEqual(run_both(source)[1], ("0\n", None))
        assertParity(source)

    def test_huge_list_repeat_is_a_fault(self):
        source = "!1-1-ťewn-100000000000-tøwp-samk.\n"
        fault = (
            "RuntimeFault",
            "tøwp (times): the repetition is too great",
            1,
            "the maximum is 100000 items",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_negative_ronɣ_is_empty(self):
        source = "!əx100000000000-ronɣ-samk.\n"
        self.assertEqual(run_both(source)[1], ("0\n", None))
        assertParity(source)

    def test_ability_cannot_key_a_book(self):
        source = "^ťe-f:\n    ^lo-1-'iţpənn.\n!f-naķm-1-1-tekt.\n"
        fault = (
            "RuntimeFault",
            "a book cannot be keyed by a ability ('tekt')",
            3,
            None,
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_research_of_non_utf8_is_a_fault(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "bad.rukx").write_bytes(b"\xff")
            source = '!"bad.rukx"-brøtjt.\n'
            compiled, walked = run_both(source, base_dir=td)
            self.assertIsInstance(compiled[1], tuple)
            self.assertEqual(compiled[1][0], "RuntimeFault")
            self.assertIn("cannot read", compiled[1][1])
            assertParity(source)

    def test_huge_ronɣ_is_a_fault(self):
        source = "!100000000000-ronɣ-samk.\n"
        fault = (
            "RuntimeFault",
            "ronɣ (turns): the count is too great",
            1,
            "the maximum is 100000 items",
        )
        self.assertEqual(run_both(source)[1], ("", fault))
        assertParity(source)

    def test_ronɣ_stops_at_100000(self):
        over = "!100001-ronɣ-samk.\n"
        fault = (
            "RuntimeFault",
            "ronɣ (turns): the count is too great",
            1,
            "the maximum is 100000 items",
        )
        self.assertEqual(run_both(over)[1], ("", fault))
        assertParity(over)
        at = "!100000-ronɣ-samk.\n"
        self.assertEqual(run_both(at)[1], ("100000\n", None))
        assertParity(at)

    def test_number_and_truth_are_different_book_keys(self):
        # 1 and əxbytp, and the text key "1", stay distinct in every key verb.
        source = (
            "^xe-əxbytp-5-1-9-2-tekt-b-ţə''.\n"
            "!b.\n"
            "!b-samk.\n"
            "!b-1-tapq,b-əxbytp-tapq.\n"
            "!b-rukxtekt.\n"
            "!b-rukxtekt-0-tapq-πøkk,b-rukxtekt-1-tapq-πøkk.\n"
            "!1-b-dl,əxbytp-b-dl,bytp-b-dl,0-b-dl.\n"
            "^xe-7-b-1-tapq-ţə''.\n"
            "!b-samk,b-1-tapq.\n"
            "^xe-b-1-čxət'-gone-ţə''.\n"
            "!gone,b,1-b-dl,əxbytp-b-dl.\n"
            "^xe-1-4-1-tekt-c-ţə''.\n"
            "^xe-8-c-əxbytp-tapq-ţə''.\n"
            "!c,c-samk.\n"
            "^xe-\"1\"-7-1-8-2-tekt-t-ţə''.\n"
            '!t-samk,t-"1"-tapq,t-1-tapq.\n'
        )
        stdout = (
            "əxbytp-5-1-9-2-tekt\n"
            "2\n"
            "9 5\n"
            "əxbytp-1-2-ťewn\n"
            "wija'x asərθ\n"
            "əxbytp əxbytp bytp bytp\n"
            "2 7\n"
            "7 əxbytp-5-1-tekt bytp əxbytp\n"
            "1-4-əxbytp-8-2-tekt 2\n"
            "2 7 8\n"
        )
        self.assertEqual(run_both(source)[1], (stdout, None))
        assertParity(source)

    def test_mistake_message_is_the_spoken_form(self):
        caught = (
            "^baqilx:\n"
            "    ^xe-0a-ɬšeɴazv.\n"
            "^qit:\n"
            "    !dekp,dekp-πøkk.\n"
            "^baqilx:\n"
            "    ^xe-1-2-2-ťewn-ɬšeɴazv.\n"
            "^qit:\n"
            "    !dekp-πøkk.\n"
        )
        self.assertEqual(run_both(caught)[1], ("0a asərθ\nťewn\n", None))
        assertParity(caught)
        cases = (
            ("^xe-0a-ɬšeɴazv.\n", "0a"),
            ("^xe-1-2-2-ťewn-ɬšeɴazv.\n", "1-2-2-ťewn"),
            ("^xe-1-2-2-ťewn-3-2-ťewn-ɬšeɴazv.\n", "1-2-2-ťewn-3-2-ťewn"),
            ('^xe-"bad"-ɬšeɴazv.\n', "bad"),
            ("^xe-əxbytp-ɬšeɴazv.\n", "əxbytp"),
            ("^xe-əixiww-ɬšeɴazv.\n", "əixiww"),
            ('^xe-"a"-1-1-tekt-ɬšeɴazv.\n', '"a"-1-1-tekt'),
        )
        for source, message in cases:
            fault = ("UserMistake", message, 1, None)
            self.assertEqual(run_both(source)[1], ("", fault), source)
            assertParity(source)

    def test_zero_and_false_stay_distinct_and_books_still_walk_and_copy(self):
        source = (
            "^xe-0-4-bytp-6-2-tekt-b-ţə''.\n"
            "!b,b-samk,b-0-tapq,b-bytp-tapq,b-rukxtekt.\n"
            '^xe-1-"n"-2-1-tekt-əxbytp-"t"-3-1-tekt-2-tekt-outer-ţə\'\'.\n'
            "!outer.\n"
            "^xe-1-8-əxbytp-3-2-tekt-b-ţə''.\n"
            "^aχəw'-k-dl-b:\n"
            "    !k,k-πøkk,b-k-tapq.\n"
            "^xe-1-2-1-tekt-orig-ţə''.\n"
            "^xe-orig-tluxt-copy-ţə''.\n"
            "^xe-4-copy-1-tapq-ţə''.\n"
            "^xe-6-copy-əxbytp-tapq-ţə''.\n"
            "!orig,copy,copy-samk.\n"
        )
        stdout = (
            "0-4-bytp-6-2-tekt 2 4 6 0-bytp-2-ťewn\n"
            '1-"n"-2-1-tekt-əxbytp-"t"-3-1-tekt-2-tekt\n'
            "1 asərθ 8\n"
            "əxbytp wija'x 3\n"
            "1-2-1-tekt 1-4-əxbytp-6-2-tekt 2\n"
        )
        self.assertEqual(run_both(source)[1], (stdout, None))
        assertParity(source)

    def test_bug_g_bench_treewalk_typeerror(self):
        compiled = _bench_result(False)
        walked = _bench_result(True)
        if compiled != walked:
            raise AssertionError(f"compiled engine and tree-walker disagree\ncompiled: {compiled!r}\ntree-walker: {walked!r}")


_BIND_Y = "bind it first: ^xe-VALUE-y-ţə''.  Or run `python -m phyx words` for the lexicon."


class AssertMessageTests(unittest.TestCase):
    """An assert message runs only when the condition is false, after the condition."""

    def _agree(self, source, expected, *, persistent=False):
        compiled, walked = run_both(source, persistent=persistent)
        self.assertEqual(
            compiled,
            walked,
            f"compiled engine and tree-walker disagree\ncompiled: {compiled!r}\ntree-walker: {walked!r}",
        )
        self.assertEqual(walked, expected, source)
        assertParity(source, persistent=persistent)

    def test_passing_assert_skips_a_message_that_would_fault(self):
        self._agree('^ǩaπa-1-1-ǆ\'ynpp,"ab"-1-mɒɣg.\n!"after".\n', ("after\n", None))
        # A checked load in the message is a statement too, and it stays in the failure branch.
        self._agree('^ǩaπa-1-1-ǆ\'ynpp,y.\n!"after".\n', ("after\n", None))

    def test_passing_assert_skips_a_side_effect(self):
        source = "^xe-0-z-ţə''.\n^ǩaπa-1-1-ǆ'ynpp,z-1-babg-z-ţə''.\n!z.\n"
        self._agree(source, ("0\n", None))

    def test_failing_assert_message_is_the_same_text(self):
        cases = (
            ('^ǩaπa-bytp,"nope".\n', "ǩaπa (must) was not satisfied: nope", 1),
            ("^ǩaπa-bytp,2-1-babg.\n", "ǩaπa (must) was not satisfied: 3", 1),
            ('^ǩaπa-bytp,"a"-"b"-babg.\n', "ǩaπa (must) was not satisfied: ab", 1),
            ("^xe-\"hi\"-z-ţə''.\n^ǩaπa-bytp,z.\n", "ǩaπa (must) was not satisfied: hi", 2),
        )
        for source, message, line in cases:
            self._agree(source, ("", ("RuntimeFault", message, line, None)))

    def test_condition_fault_wins_over_a_message_fault(self):
        source = '^ǩaπa-"ab"-1-mɒɣg,1-0-χɬkevk.\n'
        fault = (
            "RuntimeFault",
            "'mɒɣg' needs a number, got rukx (text)",
            1,
            None,
        )
        self._agree(source, ("", fault))

    def test_name_assigned_in_a_message_is_bound_only_when_it_ran(self):
        passing = "^ǩaπa-1-1-ǆ'ynpp,1-y-ţə''.\n!y.\n"
        unknown = ("RuntimeFault", "unknown word 'y'", 2, _BIND_Y)
        self._agree(passing, ("", unknown))
        caught = "^baqilx:\n    ^ǩaπa-bytp,7-y-ţə''.\n!y.\n"
        self._agree(caught, ("7\n", None))
        # The same local, inside an ability, must not surface as UnboundLocalError.
        in_ability = "^ťe-f:\n    ^ǩaπa-1-1-ǆ'ynpp,1-y-ţə''.\n    !y.\n^xe-f.\n"
        self._agree(in_ability, ("", ("RuntimeFault", "unknown word 'y'", 3, _BIND_Y)))
        caught_inside = "^ťe-f:\n    ^baqilx:\n        ^ǩaπa-bytp,7-y-ţə''.\n    !y.\n^xe-f.\n"
        self._agree(caught_inside, ("7\n", None))

    def test_assert_inside_an_ability_a_loop_and_a_try(self):
        ability = '^ťe-f:\n    ^ǩaπa-1-1-ǆ\'ynpp,"ab"-1-mɒɣg.\n    !"inside".\n^xe-f.\n!"after".\n'
        self._agree(ability, ("inside\nafter\n", None))
        loop = "^xe-0-z-ţə''.\n^aχəw'-i-dl-2-ronɣ:\n    ^ǩaπa-1-1-ǆ'ynpp,z-1-babg-z-ţə''.\n!z.\n"
        self._agree(loop, ("0\n", None))
        tried = '^baqilx:\n    ^ǩaπa-1-1-ǆ\'ynpp,"ab"-1-mɒɣg.\n    !"inside".\n^qit:\n    !"caught".\n!"after".\n'
        self._agree(tried, ("inside\nafter\n", None))

    def test_persistent_session_skips_the_message(self):
        faulting = '^ǩaπa-1-1-ǆ\'ynpp,"ab"-1-mɒɣg.\n!"after".\n'
        self._agree(faulting, ("after\n", None), persistent=True)
        side = "^xe-0-z-ţə''.\n^ǩaπa-1-1-ǆ'ynpp,z-1-babg-z-ţə''.\n!z.\n"
        self._agree(side, ("0\n", None), persistent=True)

    def test_message_can_call_a_user_ability(self):
        passing = '^ťe-f:\n    !"ran".\n    ^lo-1-\'iţpənn.\n^ǩaπa-1-1-ǆ\'ynpp,f.\n!"after".\n'
        self._agree(passing, ("after\n", None))
        failing = '^ťe-msg:\n    !"ran".\n    ^lo-"no"-\'iţpənn.\n^ǩaπa-bytp,msg.\n'
        fault = ("RuntimeFault", "ǩaπa (must) was not satisfied: no", 4, None)
        self._agree(failing, ("ran\n", fault))


class PersistentFaultChainTests(unittest.TestCase):
    """A fault inside an ability defined in an earlier sentence names that ability."""

    def _same_fault(self, chunks, chain, frames):
        compiled_text = _format_chunk_fault(chunks, treewalk=False)
        walked_text = _format_chunk_fault(chunks, treewalk=True)
        self.assertEqual(compiled_text, walked_text)
        self.assertIn(f"\n  in abilities: {chain}", compiled_text)
        compiled = _run_chunks(chunks, treewalk=False)
        walked = _run_chunks(chunks, treewalk=True)
        self.assertEqual(compiled, walked)
        self.assertEqual(compiled[1][4], frames)
        return compiled_text

    def test_fault_in_ability_defined_earlier(self):
        chunks = ("^ťe-f:\n    !1-0-χɬkevk.\n", "!f.\n")
        self._same_fault(chunks, "f", ("f",))

    def test_chain_across_three_sentences(self):
        # h is defined first, g (which calls h) second, and g is called third.
        chunks = (
            "^ťe-h:\n    !1-0-χɬkevk.\n",
            "^ťe-g:\n    ^xe-h.\n",
            "!g.\n",
        )
        self._same_fault(chunks, "g → h", ("g", "h"))

    def test_recursive_fault_in_ability_defined_earlier(self):
        chunks = (
            "^ťe-n-f:\n    ^ba-n-1-grmɒɣg:\n        !1-0-χɬkevk.\n    ^lo-n-1-mɒɣg-f-'iţpənn.\n",
            "!2-f.\n",
        )
        self._same_fault(chunks, "f x3", ("f", "f", "f"))

    def test_redefined_ability_uses_the_later_fault(self):
        chunks = (
            "^ťe-f:\n    !1-0-χɬkevk.\n",
            '^ťe-f:\n    !1-"a"-babg.\n',
            "!f.\n",
        )
        text = self._same_fault(chunks, "f", ("f",))
        self.assertIn("cannot add asərθ (number) and rukx (text)", text)
        self.assertNotIn("nothing can be distributed into zero parts", text)

    def test_later_sentence_calls_ability_that_calls_sibling(self):
        # Both abilities are defined in the first sentence. A later sentence calls g.
        chunks = (
            "^ťe-h:\n    !1-0-χɬkevk.\n^ťe-g:\n    ^xe-h.\n",
            "!g.\n",
        )
        self._same_fault(chunks, "g → h", ("g", "h"))

    def test_same_program_in_one_sentence(self):
        chunks = ("^ťe-h:\n    !1-0-χɬkevk.\n^ťe-g:\n    ^xe-h.\n!g.\n",)
        self._same_fault(chunks, "g → h", ("g", "h"))


_DIV = (
    "ɬšeɴazv [runtime] (line 3): nothing can be distributed into zero parts\n"
    "     3 |     !1-0-χɬkevk.\n"
    "  in abilities: {chain}\n"
    "  hint: χɬkevk is floor division; the second object is the number of parts and cannot be 0"
)


def _format_program(source, *, treewalk, base_dir=None, record=False):
    """Formatted fault from one program. ``record`` keeps the defining text on abilities."""
    out = io.StringIO()
    program = parse(source, base_dir=base_dir)
    interp = Interpreter(stdout=out, base_dir=base_dir, treewalk=treewalk)
    try:
        if record:
            interp.run(program, source=source)
        else:
            interp.run(program)
    except PhyrexianError as err:
        return format_error(err, source)
    raise AssertionError(f"expected a fault, got {out.getvalue()!r}")


def _format_session(chunks, *, treewalk):
    """Formatted fault from a persistent session that records each chunk's text."""
    out = io.StringIO()
    interp = Interpreter(stdout=out, persistent=True, treewalk=treewalk)
    for source in chunks:
        program = parse(source, known_functions=interp.known_functions())
        try:
            interp.run(program, source=source)
        except PhyrexianError as err:
            return format_error(err, source)
    raise AssertionError(f"expected a fault, got {out.getvalue()!r}")


class DefiningSourceTests(unittest.TestCase):
    def _both_program(self, source, *, base_dir=None, record=False):
        compiled = _format_program(source, treewalk=False, base_dir=base_dir, record=record)
        walked = _format_program(source, treewalk=True, base_dir=base_dir, record=record)
        self.assertEqual(compiled, walked)
        return compiled

    def _both_session(self, chunks):
        compiled = _format_session(chunks, treewalk=False)
        walked = _format_session(chunks, treewalk=True)
        self.assertEqual(compiled, walked)
        return compiled

    def test_included_ability_shows_the_library_line(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "lib.phyx").write_text(
                '^ťe-f:\n    !"a".\n    !1-0-χɬkevk.\n',
                encoding="utf-8",
                newline="\n",
            )
            main = '!"lib.phyx"-bukð.\n!"x".\n!"main line three".\n!f.\n'
            shown = self._both_program(main, base_dir=folder)
        self.assertEqual(shown, "lib.phyx: " + _DIV.format(chain="f"))
        self.assertNotIn("main line three", shown)

    def test_repl_chunk_shows_the_defining_line_when_the_caller_is_shorter(self):
        chunks = ('^ťe-f:\n    !"a".\n    !1-0-χɬkevk.\n', "!f.\n")
        shown = self._both_session(chunks)
        self.assertEqual(shown, _DIV.format(chain="f"))
        self.assertIn("    !1-0-χɬkevk.", shown)

    def test_repl_chunk_does_not_show_the_calling_line(self):
        chunks = (
            '^ťe-f:\n    !"a".\n    !1-0-χɬkevk.\n',
            '!"x".\n!"calling line two".\n!"x".\n!f.\n',
        )
        shown = self._both_session(chunks)
        self.assertEqual(shown, _DIV.format(chain="f"))
        self.assertNotIn("calling line two", shown)
        self.assertNotIn('!"x".', shown)

    def test_fault_in_main_after_an_include_shows_main(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "lib.phyx").write_text("^ťe-f:\n    !1.\n", encoding="utf-8", newline="\n")
            main = '!"lib.phyx"-bukð.\n!1-0-χɬkevk.\n'
            shown = self._both_program(main, base_dir=folder)
        self.assertEqual(
            shown,
            "ɬšeɴazv [runtime] (line 2): nothing can be distributed into zero parts\n"
            "     2 | !1-0-χɬkevk.\n"
            "  hint: χɬkevk is floor division; the second object is the number of parts and cannot be 0",
        )
        self.assertNotIn("lib.phyx:", shown)

    def test_same_text_is_unchanged(self):
        source = '^ťe-f:\n    !"a".\n    !1-0-χɬkevk.\n!f.\n'
        shown = self._both_program(source)
        self.assertEqual(shown, _DIV.format(chain="f"))
        recorded = self._both_program(source, record=True)
        self.assertEqual(recorded, shown)

    def test_include_toplevel_fault_names_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "lib.phyx").write_text("!1-0-χɬkevk.\n", encoding="utf-8", newline="\n")
            shown = self._both_program('!"lib.phyx"-bukð.\n', base_dir=folder)
        self.assertEqual(
            shown,
            "lib.phyx: ɬšeɴazv [runtime] (line 1): nothing can be distributed into zero parts\n"
            "     1 | !1-0-χɬkevk.\n"
            "  hint: χɬkevk is floor division; the second object is the number of parts and cannot be 0",
        )

    def test_nested_abilities_from_three_chunks_show_the_inner_line(self):
        # g does not exist when f is parsed, so f activates it at run time.
        chunks = (
            "^ťe-f:\n    ^lo-0-ťewn-g-čtəčpliɣn.\n",
            '^ťe-g:\n    !"from-g".\n    !1-0-χɬkevk.\n',
            '!"caller-one".\n!"caller-two".\n!"caller-three".\n!f.\n',
        )
        shown = self._both_session(chunks)
        self.assertEqual(shown, _DIV.format(chain="f → g"))
        self.assertNotIn("caller-three", shown)
        self.assertNotIn("from-g", shown)

    def test_caught_fault_does_not_stick_to_the_next_one(self):
        chunks = (
            '^ťe-f:\n    !"inside-f".\n    !1-0-χɬkevk.\n',
            '^baqilx:\n    ^xe-f.\n!"after-catch"-1-babg.\n',
        )
        shown = self._both_session(chunks)
        self.assertIn('!"after-catch"-1-babg.', shown)
        self.assertIn("cannot add", shown)
        self.assertNotIn("inside-f", shown)
        self.assertNotIn("distributed into zero", shown)
        self.assertNotIn("lib.phyx", shown)


if __name__ == "__main__":
    unittest.main()
