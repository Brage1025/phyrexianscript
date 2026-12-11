"""``phyx new`` must only accept names whose scaffold runs, and ``fmt`` must read ``.vphyx``."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from phyx.cli import main
from phyx.scaffold import create
from phyx.testing import run_test_file
from phyx.vertical import from_vertical

ROOT = Path(__file__).resolve().parent.parent


class ScaffoldNameTests(unittest.TestCase):
    def test_letter_names_pass_their_own_test(self):
        for name in ("greet", "Greet", "abc", "face", "dead", "x", "m", "tool"):
            with self.subTest(name=name):
                folder = Path(tempfile.mkdtemp())
                _program, test = create(name, directory=folder)
                result = run_test_file(test)
                self.assertTrue(result.ok, result.detail)

    def test_name_n_does_not_clash_with_the_parameter(self):
        folder = Path(tempfile.mkdtemp())
        _program, test = create("n", directory=folder)
        result = run_test_file(test)
        self.assertTrue(result.ok, result.detail)

    def test_digits_and_underscore_are_refused_with_a_clear_message(self):
        for name in ("demo2", "x1", "a1b", "my_tool", "_x", "hello_world", "a_1", "9lives"):
            with self.subTest(name=name):
                folder = Path(tempfile.mkdtemp())
                with self.assertRaises(ValueError) as ctx:
                    create(name, directory=folder)
                self.assertIn("letters", str(ctx.exception))
                self.assertEqual(list(folder.iterdir()), [])

    def test_cli_refuses_digit_name_with_exit_1(self):
        folder = Path(tempfile.mkdtemp())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["new", "demo2", "-d", str(folder)])
        self.assertEqual(code, 1)
        self.assertIn("letters", err.getvalue())
        self.assertEqual(list(folder.iterdir()), [])

    def test_ascii_scaffold_for_name_n(self):
        folder = Path(tempfile.mkdtemp())
        _program, test = create("n", directory=folder, ascii_mode=True)
        result = run_test_file(test, ascii_mode=True)
        self.assertTrue(result.ok, result.detail)


class FmtVerticalTests(unittest.TestCase):
    def test_formatting_the_shipped_vertical_example_keeps_it_vertical(self):
        folder = Path(tempfile.mkdtemp())
        source = (ROOT / "examples" / "08_vertical.vphyx").read_text(encoding="utf-8")
        path = folder / "v.vphyx"
        path.write_text(source, encoding="utf-8", newline="\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["fmt", str(path)])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), source)
        self.assertEqual(from_vertical(out.getvalue()), from_vertical(source))

    def test_in_place_rewrites_vertical_and_is_idempotent(self):
        folder = Path(tempfile.mkdtemp())
        source = (ROOT / "examples" / "08_vertical.vphyx").read_text(encoding="utf-8")
        path = folder / "v.vphyx"
        path.write_text(source, encoding="utf-8", newline="\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["fmt", "-i", str(path)]), 0)
            self.assertEqual(main(["fmt", "-i", str(path)]), 0)
        self.assertEqual(path.read_text(encoding="utf-8"), source)

    def test_fault_in_a_vertical_file_shows_the_row_text(self):
        folder = Path(tempfile.mkdtemp())
        from phyx.vertical import to_vertical

        path = folder / "bad.vphyx"
        path.write_text(to_vertical('!"never closed.\n'), encoding="utf-8", newline="\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["fmt", str(path)])
        self.assertEqual(code, 1)
        self.assertIn('!"never closed.', err.getvalue())
