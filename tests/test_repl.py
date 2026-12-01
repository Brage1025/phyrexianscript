import io
import unittest
from unittest import mock

from phyx import ast
from phyx.interpreter import Interpreter
from phyx.parser import parse
from phyx.repl import Repl, is_complete


class CompletenessTests(unittest.TestCase):
    def test_single_sentence(self):
        self.assertTrue(is_complete("!x.\n"))
        self.assertTrue(is_complete("^xe-1-x-ţə''.\n"))
        self.assertFalse(is_complete("^xe-1-x-ţə''"))
        self.assertFalse(is_complete(""))

    def test_body_waits_for_blank_or_dedent(self):
        self.assertFalse(is_complete("^ťe-n-f:\n"))
        self.assertFalse(is_complete("^ťe-n-f:\n    !n.\n"))
        self.assertTrue(is_complete("^ťe-n-f:\n    !n.\n\n"))

    def test_comment_only_is_not_a_program(self):
        self.assertFalse(is_complete("^rukx a note\n"))


class SessionTests(unittest.TestCase):
    def _run(self, *lines: str, ascii_mode: bool = False) -> str:
        out = io.StringIO()
        Repl(stdin=io.StringIO(), stdout=out, ascii_mode=ascii_mode, intro=False).run(lines=list(lines))
        return out.getvalue()

    def test_put_and_speak(self):
        out = self._run("^xe-5-x-ţə''.", "!x.")
        self.assertEqual(out, "5\n")

    def test_ability_survives_across_sentences(self):
        out = self._run(
            "^ťe-n-dub:",
            "    ^lo-n-ķus'ər-'iţpənn.",
            "",
            "!4-dub.",
        )
        self.assertEqual(out, "8\n")

    def test_grammar_error_does_not_kill_the_session(self):
        out = self._run("!1-babg.", "!ķu.")
        self.assertIn("ɬšeɴazv [grammar]", out)
        self.assertTrue(out.strip().endswith("2"))

    def test_commands(self):
        out = self._run(".words", ".names", ".ascii", ".help", ".nope", ".quit")
        self.assertIn("ţə''", out)
        self.assertIn("(none)", out)
        self.assertIn("ASCII spelling is on", out)
        self.assertIn("mood/tense marker", out)
        self.assertIn("unknown command", out)

    def test_ascii_sentence(self):
        out = self._run("^xe-0a-x-TTE''.", "!x.", ascii_mode=True)
        self.assertEqual(out, "0a\n")

    def test_names_after_binding(self):
        out = self._run("^xe-1-x-ţə''.", ".names")
        self.assertIn("x=1", out)

    def test_load_missing(self):
        out = self._run(".load")
        self.assertIn("needs a path", out)

    def test_load_file(self):
        from pathlib import Path

        lib = Path(__file__).resolve().parent.parent / "examples" / "lib_asərθ.phyx"
        out = self._run(f".load {lib}", "!əx4-abs.")
        self.assertTrue(out.strip().endswith("4"), out)


class TurnInterruptTests(unittest.TestCase):
    def _run_stdin(self, text: str) -> tuple[int, str]:
        out = io.StringIO()
        code = Repl(stdin=io.StringIO(text), stdout=out, intro=False).run()
        return code, out.getvalue()

    def test_interrupt_in_command_continues(self):
        real = Repl._command
        seen = {"n": 0}

        def once(self, line: str) -> bool:
            seen["n"] += 1
            if seen["n"] == 1:
                raise KeyboardInterrupt
            return real(self, line)

        with mock.patch.object(Repl, "_command", once):
            code, out = self._run_stdin(".help\n!1.\n")
        self.assertEqual(seen["n"], 2)
        self.assertEqual(code, 0)
        self.assertEqual(out, "φyrx> \nφyrx> 1\nφyrx> \n")

    def test_interrupt_in_is_complete_continues(self):
        real = is_complete
        seen = {"n": 0}

        def once(source: str) -> bool:
            seen["n"] += 1
            if seen["n"] == 1:
                raise KeyboardInterrupt
            return real(source)

        with mock.patch("phyx.repl.is_complete", once):
            code, out = self._run_stdin("!9.\n!1.\n")
        self.assertEqual(seen["n"], 2)
        self.assertEqual(code, 0)
        self.assertEqual(out, "φyrx> \nφyrx> 1\nφyrx> \n")

    def test_interrupt_in_load_continues(self):
        real = Interpreter.include
        seen = {"n": 0, "path": ""}

        def once(self, path: str) -> None:
            seen["n"] += 1
            seen["path"] = path
            if seen["n"] == 1:
                raise KeyboardInterrupt
            return real(self, path)

        with mock.patch.object(Interpreter, "include", once):
            code, out = self._run_stdin(".load some_path\n!1.\n")
        self.assertEqual(seen["n"], 1)
        self.assertEqual(seen["path"], "some_path")
        self.assertEqual(code, 0)
        self.assertEqual(out, "φyrx> \nφyrx> 1\nφyrx> \n")

    def test_interrupt_discards_partial_body(self):
        # The opener stays in the buffer. Ctrl-C hits the next is_complete,
        # while that half-typed body is sitting there.
        real = is_complete
        seen = {"n": 0}

        def once(source: str) -> bool:
            seen["n"] += 1
            if seen["n"] == 2:
                raise KeyboardInterrupt
            return real(source)

        text = "^ba-1-0-korxgr:\n    !9.\n!1.\n"
        with mock.patch("phyx.repl.is_complete", once):
            code, out = self._run_stdin(text)
        self.assertEqual(seen["n"], 3)
        self.assertEqual(code, 0)
        self.assertEqual(out, "φyrx>   ...> \nφyrx> 1\nφyrx> \n")


class KnownFunctionsTests(unittest.TestCase):
    def test_seeded_ability_is_a_call(self):
        (stmt,) = parse("!1-2-f.", known_functions={"f": 2})
        self.assertIsInstance(stmt.exprs[0], ast.UserCall)

    def test_redefine_seeded_ability(self):
        interp = Interpreter(stdout=io.StringIO())
        interp.run(parse("^ťe-f:\n    ^lo-1-'iţpənn."))
        interp.run(parse("^ťe-f:\n    ^lo-ķu-'iţpənn.", known_functions=interp.known_functions()))
        out = io.StringIO()
        interp.out = out
        interp.run(parse("!f.", known_functions=interp.known_functions()))
        self.assertEqual(out.getvalue(), "2\n")


if __name__ == "__main__":
    unittest.main()
