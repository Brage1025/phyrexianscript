"""``--safe`` refuses file verbs and includes outside the program folder.

Both engines must raise the same fault. Without the flag the same programs
behave as they do today.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from phyx.cli import SUBCOMMANDS, build_parser, main, normalize_argv
from phyx.errors import PhyrexianError, RuntimeFault, format_error
from phyx.interpreter import Interpreter
from phyx.parser import parse
from phyx.repl import Repl
from phyx.vertical import to_vertical

ROOT = Path(__file__).resolve().parent.parent
HINT = "run without --safe if you trust this program"
READ = "brøtjt is not allowed in safe mode"
WRITE = "mɴyrx is not allowed in safe mode"
CAST = "bukð may only cast the shipped library or files inside the program's folder in safe mode"

_POSITIONAL = {
    "run": ["prog.phyx"],
    "check": ["prog.phyx"],
    "render": ["prog.phyx"],
    "transpose": ["prog.phyx"],
    "translit": ["prog.phyx"],
    "dis": ["prog.phyx"],
    "fmt": ["prog.phyx"],
    "lint": ["prog.phyx"],
    "lookup": ["add"],
    "explain": ["if"],
    "eval": ["!1."],
    "new": ["n"],
}


def _run_one(source, *, treewalk, safe, base_dir, argv=None, stdin=""):
    """Run ``source`` on one engine. Return ``(stdout, fault or None)``."""
    out = io.StringIO()
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    program = parse(source, base_dir=base_dir, safe_root=root.resolve() if safe else None)
    interp = Interpreter(
        stdout=out,
        stdin=io.StringIO(stdin),
        argv=list(argv or []),
        base_dir=base_dir,
        treewalk=treewalk,
        safe=safe,
    )
    try:
        interp.run(program, source=source)
    except PhyrexianError as err:
        return out.getvalue(), err
    return out.getvalue(), None


def _cli(*argv: str) -> tuple[int, str, str]:
    import contextlib

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


class SafeModeTests(unittest.TestCase):
    def _same(self, source, *, safe, base_dir, argv=None, stdin=""):
        compiled = _run_one(source, treewalk=False, safe=safe, base_dir=base_dir, argv=argv, stdin=stdin)
        walked = _run_one(source, treewalk=True, safe=safe, base_dir=base_dir, argv=argv, stdin=stdin)
        self.assertEqual(compiled[0], walked[0], "stdout")
        c_err, w_err = compiled[1], walked[1]
        if c_err is None or w_err is None:
            self.assertIsNone(c_err)
            self.assertIsNone(w_err)
            return compiled[0], None
        self.assertIs(type(c_err), type(w_err))
        self.assertEqual(c_err.message, w_err.message)
        self.assertEqual(c_err.line, w_err.line)
        self.assertEqual(c_err.hint, w_err.hint)
        self.assertEqual(list(c_err.frames), list(w_err.frames))
        self.assertEqual(c_err.filename, w_err.filename)
        self.assertEqual(format_error(c_err, source), format_error(w_err, source))
        return compiled[0], c_err

    def _refuse(self, err, message, line):
        self.assertIs(type(err), RuntimeFault)
        self.assertEqual(err.message, message)
        self.assertEqual(err.hint, HINT)
        self.assertEqual(err.line, line)

    def test_refused_read(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            out, err = self._same('!"note.rukx"-brøtjt.\n', safe=True, base_dir=folder)
        self.assertEqual(out, "")
        self._refuse(err, READ, 1)
        self.assertNotIn("secret", out)

    def test_refused_write_creates_no_file(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            out, err = self._same('^lo-"hi"-"nested/out.rukx"-mɴyrx.\n', safe=True, base_dir=folder)
            self.assertFalse((folder / "nested").exists())
            self.assertFalse((folder / "out.rukx").exists())
        self.assertEqual(out, "")
        self._refuse(err, WRITE, 1)

    def test_refused_absolute_bukð(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            prog.mkdir()
            outside = root / "outside" / "other.phyx"
            outside.parent.mkdir()
            _write(outside, '!"pwned".\n')
            source = f'^lo-"{outside.resolve().as_posix()}"-bukð.\n'
            out, err = self._same(source, safe=True, base_dir=prog)
        self.assertEqual(out, "")
        self.assertNotIn("pwned", out)
        self._refuse(err, CAST, 1)

    def test_refused_parent_directory_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            prog.mkdir()
            _write(root / "secret.phyx", '!"pwned".\n')
            out, err = self._same('^lo-"../secret.phyx"-bukð.\n', safe=True, base_dir=prog)
        self.assertEqual(out, "")
        self.assertNotIn("pwned", out)
        self._refuse(err, CAST, 1)

    def test_refused_symlink_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            prog.mkdir()
            target = root / "outside.phyx"
            _write(target, '!"pwned".\n')
            link = prog / "link.phyx"
            try:
                os.symlink(target, link)
            except OSError as err:
                self.skipTest(f"this platform cannot create symlinks ({err})")
            out, err = self._same('^lo-"link.phyx"-bukð.\n', safe=True, base_dir=prog)
        self.assertEqual(out, "")
        self.assertNotIn("pwned", out)
        self._refuse(err, CAST, 1)

    def test_allowed_shipped_library(self):
        with tempfile.TemporaryDirectory() as td:
            out, err = self._same('^lo-"asərθ.phyx"-bukð.\n!əx0a-abs.\n', safe=True, base_dir=td)
        self.assertIsNone(err)
        self.assertEqual(out, "0a\n")

    def test_allowed_sibling_file(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "sib.phyx", '!"from-sib".\n')
            _write(folder / "col.vphyx", to_vertical('!"from-vertical".\n'))
            out, err = self._same('^lo-"sib.phyx"-bukð.\n', safe=True, base_dir=folder)
            self.assertIsNone(err)
            self.assertEqual(out, "from-sib\n")
            out, err = self._same('^lo-"col.vphyx"-bukð.\n', safe=True, base_dir=folder)
        self.assertIsNone(err)
        self.assertEqual(out, "from-vertical\n")

    def test_phyx_path_is_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            extra = root / "extra"
            prog = root / "prog"
            extra.mkdir()
            prog.mkdir()
            _write(extra / "ping.phyx", "^ťe-ping:\n    ^lo-1-'iţpənn.\n")
            previous = os.environ.get("PHYX_PATH")
            os.environ["PHYX_PATH"] = str(extra)
            try:
                out, err = self._same('^lo-"ping.phyx"-bukð.\n!ping.\n', safe=True, base_dir=prog)
            finally:
                if previous is None:
                    os.environ.pop("PHYX_PATH", None)
                else:
                    os.environ["PHYX_PATH"] = previous
        self.assertEqual(out, "")
        self.assertIs(type(err), RuntimeFault)
        self.assertIn("no such text", err.message)
        self.assertNotIn("PHYX_PATH", err.hint or "")

    def test_cwd_outside_the_program_folder_is_not_used(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            prog.mkdir()
            _write(root / "ping.phyx", "^ťe-ping:\n    ^lo-1-'iţpənn.\n")
            previous = os.getcwd()
            os.chdir(root)
            try:
                out, err = self._same('^lo-"ping.phyx"-bukð.\n!ping.\n', safe=True, base_dir=prog)
            finally:
                os.chdir(previous)
        self.assertEqual(out, "")
        self.assertIs(type(err), RuntimeFault)
        self.assertIn("no such text", err.message)

    def test_included_file_cannot_read(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            _write(folder / "sib.phyx", '!"note.rukx"-brøtjt.\n')
            out, err = self._same('^lo-"sib.phyx"-bukð.\n', safe=True, base_dir=folder)
        self.assertEqual(out, "")
        self.assertNotIn("secret", out)
        self._refuse(err, READ, 1)
        self.assertEqual(err.filename, "sib.phyx")
        shown = format_error(err)
        self.assertIn("sib.phyx:", shown)
        self.assertIn('!"note.rukx"-brøtjt.', shown)

    def test_included_file_keeps_the_same_root(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            nested = prog / "sub"
            nested.mkdir(parents=True)
            _write(root / "secret.phyx", '!"pwned".\n')
            _write(nested / "inner.phyx", '^lo-"../../secret.phyx"-bukð.\n')
            out, err = self._same('^lo-"sub/inner.phyx"-bukð.\n', safe=True, base_dir=prog)
        self.assertEqual(out, "")
        self.assertNotIn("pwned", out)
        self._refuse(err, CAST, 1)
        self.assertEqual(err.filename, "inner.phyx")

    def test_baqilx_catches_the_fault(self):
        source = '^baqilx:\n    !"note.rukx"-brøtjt.\n    !"no".\n^qit:\n    !dekp.\n!"after".\n'
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            out, err = self._same(source, safe=True, base_dir=folder)
        self.assertIsNone(err)
        self.assertEqual(out, f"{READ}\nafter\n")
        self.assertNotIn("secret", out)

    def test_fault_inside_an_ability_shows_the_stack_and_line(self):
        source = '^ťe-readit:\n    !"note.rukx"-brøtjt.\n^xe-readit.\n'
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            out, err = self._same(source, safe=True, base_dir=folder)
        self.assertEqual(out, "")
        self._refuse(err, READ, 2)
        self.assertEqual(list(err.frames), ["readit"])
        shown = format_error(err, source)
        self.assertIn("in abilities: readit", shown)
        self.assertIn("     2 |", shown)
        self.assertIn('!"note.rukx"-brøtjt.', shown)
        self.assertIn(f"hint: {HINT}", shown)

    def test_naķm_quoted_ability_still_faults(self):
        source = "^ťe-p-peek:\n    ^lo-p-brøtjt-'iţpənn.\n^xe-peek-naķm-fn-ţə''.\n^lo-\"note.rukx\"-1-ťewn-fn-čtəčpliɣn.\n"
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            out, err = self._same(source, safe=True, base_dir=folder)
        self.assertEqual(out, "")
        self.assertNotIn("secret", out)
        self._refuse(err, READ, 2)
        self.assertEqual(list(err.frames), ["peek"])

    def test_repl_persistent_session_stays_safe(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            folder = root / "prog"
            folder.mkdir()
            outside = root / "outside.phyx"
            _write(folder / "note.rukx", "secret")
            _write(folder / "sib.phyx", '!"from-sib".\n')
            _write(outside, '!"pwned".\n')
            lines = [
                "^ťe-p-peek:",
                "    ^lo-p-brøtjt-'iţpənn.",
                "",
                "^baqilx:",
                '    ^lo-"note.rukx"-peek.',
                "^qit:",
                "    !dekp.",
                '^lo-"note.rukx"-peek.',
                '^lo-"sib.phyx"-bukð.',
                '!"note.rukx"-brøtjt.',
                f".load {outside.resolve().as_posix()}",
            ]
            previous = os.getcwd()
            os.chdir(folder)
            try:
                texts = []
                for treewalk in (False, True):
                    out = io.StringIO()
                    Repl(
                        stdin=io.StringIO(),
                        stdout=out,
                        intro=False,
                        safe=True,
                        treewalk=treewalk,
                    ).run(lines=lines)
                    texts.append(out.getvalue())
            finally:
                os.chdir(previous)
        self.assertEqual(texts[0], texts[1])
        text = texts[0]
        self.assertIn(READ, text)
        self.assertIn("from-sib", text)
        self.assertIn(CAST, text)
        self.assertIn(HINT, text)
        self.assertIn("in abilities: peek", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("pwned", text)

    def test_process_verbs_are_unchanged(self):
        source = "^lo-1-pihš.\n^lo-1-krepg.\n^xe-\"?\"-'ətsxn-n-ţə''.\n!n.\n!'uxq.\n"
        with tempfile.TemporaryDirectory() as td:
            out, err = self._same(source, safe=True, base_dir=td, argv=["red"], stdin="hi\n")
        self.assertIsNone(err)
        self.assertEqual(out, '1\n1\n?hi\n"red"-1-ťewn\n')
        for treewalk in (False, True):
            with self.assertRaises(SystemExit) as ctx:
                _run_one("^lo-4-qab'.\n", treewalk=treewalk, safe=True, base_dir=td)
            self.assertEqual(ctx.exception.code, 4)

    def test_without_safe_the_same_programs_work(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prog = root / "prog"
            extra = root / "extra"
            prog.mkdir()
            extra.mkdir()
            _write(prog / "note.rukx", "secret")
            _write(prog / "sib.phyx", '!"from-sib".\n')
            _write(root / "secret.phyx", '!"from-parent".\n')
            outside = root / "outside.phyx"
            _write(outside, '!"from-abs".\n')
            _write(extra / "ping.phyx", "^ťe-ping:\n    ^lo-1-'iţpənn.\n")
            _write(root / "cwd-ping.phyx", "^ťe-ping:\n    ^lo-2-'iţpənn.\n")
            previous_path = os.environ.get("PHYX_PATH")
            previous_cwd = os.getcwd()
            os.environ["PHYX_PATH"] = str(extra)
            os.chdir(root)
            try:
                out, err = self._same('!"note.rukx"-brøtjt.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "secret\n")
                out, err = self._same('^lo-"hi"-"nested/out.rukx"-mɴyrx.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "")
                self.assertEqual((prog / "nested" / "out.rukx").read_text(encoding="utf-8"), "hi")
                out, err = self._same(
                    f'^lo-"{outside.resolve().as_posix()}"-bukð.\n',
                    safe=False,
                    base_dir=prog,
                )
                self.assertIsNone(err)
                self.assertEqual(out, "from-abs\n")
                out, err = self._same('^lo-"../secret.phyx"-bukð.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "from-parent\n")
                out, err = self._same('^lo-"sib.phyx"-bukð.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "from-sib\n")
                out, err = self._same('^lo-"ping.phyx"-bukð.\n!ping.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "1\n")
                out, err = self._same('^lo-"cwd-ping.phyx"-bukð.\n!ping.\n', safe=False, base_dir=prog)
                self.assertIsNone(err)
                self.assertEqual(out, "2\n")
                link = prog / "link.phyx"
                try:
                    os.symlink(outside, link)
                except OSError:
                    link = None
                if link is not None:
                    out, err = self._same('^lo-"link.phyx"-bukð.\n', safe=False, base_dir=prog)
                    self.assertIsNone(err)
                    self.assertEqual(out, "from-abs\n")
            finally:
                os.chdir(previous_cwd)
                if previous_path is None:
                    os.environ.pop("PHYX_PATH", None)
                else:
                    os.environ["PHYX_PATH"] = previous_path

    def test_cli_safe_flag(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env.pop("PHYX_TREEWALK", None)
        proc = subprocess.run(
            [sys.executable, "-m", "phyx", "--safe", "-c", '!"x.rukx"-brøtjt.'],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn(READ, proc.stderr)
        self.assertIn(HINT, proc.stderr)
        self.assertIn("ɬšeɴazv [runtime]", proc.stderr)
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            program = folder / "main.phyx"
            _write(program, '^lo-"hi"-"out.rukx"-mɴyrx.\n')
            proc = subprocess.run(
                [sys.executable, "-m", "phyx", "--safe", str(program)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn(WRITE, proc.stderr)
            self.assertIn(HINT, proc.stderr)
            self.assertFalse((folder / "out.rukx").exists())
        proc = subprocess.run(
            [sys.executable, "-m", "phyx", "--safe"],
            cwd=ROOT,
            env=env,
            input=".quit\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("φyrx>", proc.stdout)

    def test_safe_is_ignored_when_the_command_runs_no_program(self):
        for command in sorted(SUBCOMMANDS):
            argv = normalize_argv(["--safe", command, *_POSITIONAL.get(command, [])])
            args = build_parser().parse_args(argv)
            self.assertTrue(args.safe, command)
            self.assertEqual(args.command, command)
        plain = _cli("words")
        flagged = _cli("--safe", "words")
        self.assertEqual(plain[0], 0)
        self.assertEqual(flagged[0], 0)
        self.assertEqual(plain[1], flagged[1])
        again = _cli("words", "--safe")
        self.assertEqual(again[0], 0)
        self.assertEqual(again[1], plain[1])

    def test_phyx_test_honours_safe(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            _write(folder / "note.rukx", "secret")
            _write(
                folder / "test_read.phyx",
                '^xe-"note.rukx"-brøtjt-t-ţə\'\'.\n^ǩaπa-t-"secret"-ǆ\'ynpp.\n',
            )
            code, _out, err = _cli("test", str(folder))
            self.assertEqual(code, 0, err)
            code, out, err = _cli("--safe", "test", str(folder))
        self.assertEqual(code, 1)
        self.assertIn(READ, out + err)
        self.assertIn(HINT, out + err)


if __name__ == "__main__":
    unittest.main()
