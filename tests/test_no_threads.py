"""Programs must run when the host cannot start threads."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from phyx.errors import RuntimeFault
from phyx.interpreter import run_source
from phyx.limits import call_on_stack
from tests.test_engine_parity import run_both

ROOT = Path(__file__).resolve().parent.parent
PRINT_SRC = '!5.\n!"hello".\n'
DIV_SRC = "^\u0165e-x-y-\u0262a:\n    !x-y-\u03c7\u026ckevk.\n!10-0-\u0262a.\n"
RECURSE_SRC = "^\u0165e-n-r:\n    !n-1-babg-r.\n!1-r.\n"
CAST_SRC = '!"as\u0259r\u03b8"-buk\u00f0.\n!\u0259x0a-abs.\n'
_TOO_DEEP = "the abilities called each other too deeply"


@contextlib.contextmanager
def _no_threads(**extra):
    """Force the no-thread path. Starting a thread fails the test."""
    patches = [
        patch("phyx.limits._can_thread", return_value=False),
        patch("threading.Thread.start", side_effect=AssertionError("thread started")),
    ]
    for name, value in extra.items():
        patches.append(patch(f"phyx.limits.{name}", value))
    with contextlib.ExitStack() as stack:
        for item in patches:
            stack.enter_context(item)
        yield


@contextlib.contextmanager
def _recursion_env(value: str | None):
    previous = os.environ.get("PHYX_RECURSION")
    try:
        if value is None:
            os.environ.pop("PHYX_RECURSION", None)
        else:
            os.environ["PHYX_RECURSION"] = value
        yield
    finally:
        if previous is None:
            os.environ.pop("PHYX_RECURSION", None)
        else:
            os.environ["PHYX_RECURSION"] = previous


class NoThreadTests(unittest.TestCase):
    def test_print_matches_threaded(self):
        threaded = run_both(PRINT_SRC)
        with _no_threads():
            isolated = run_both(PRINT_SRC)
        self.assertEqual(isolated, threaded)

    def test_runtime_fault_matches_threaded(self):
        threaded = run_both(DIV_SRC)
        with _no_threads():
            isolated = run_both(DIV_SRC)
        self.assertEqual(isolated, threaded)
        for _out, fault in isolated:
            self.assertIsInstance(fault, tuple)
            self.assertEqual(fault[0], "RuntimeFault")
            self.assertIsNotNone(fault[2])
            self.assertTrue(fault[1] or fault[3])

    def test_infinite_recursion_is_too_deep_on_both_engines(self):
        with _no_threads(NO_THREAD_RECURSION=1000):
            compiled, walked = run_both(RECURSE_SRC)
        for label, result in (("compiled", compiled), ("tree-walker", walked)):
            with self.subTest(engine=label):
                _out, fault = result
                self.assertIsInstance(fault, tuple, result)
                self.assertEqual(fault[1], _TOO_DEEP)

    def test_ceiling_is_lowered(self):
        from phyx import limits

        seen: list[int] = []

        def record() -> None:
            seen.append(sys.getrecursionlimit())

        def boom() -> None:
            seen.append(sys.getrecursionlimit())
            raise RuntimeError("boom")

        with _no_threads():
            previous = sys.getrecursionlimit()
            with _recursion_env(None):
                seen.clear()
                call_on_stack(record)
                self.assertEqual(seen, [limits.NO_THREAD_RECURSION])
                self.assertEqual(sys.getrecursionlimit(), previous)

            # 100000 does not fit the 64 MiB thread (MAX_RECURSION is 16384).
            # 10000 is valid there and still above the no-thread ceiling.
            with _recursion_env("500"):
                seen.clear()
                call_on_stack(record)
                self.assertEqual(seen, [500])
                self.assertEqual(sys.getrecursionlimit(), previous)

            with _recursion_env("10000"):
                seen.clear()
                call_on_stack(record)
                self.assertEqual(seen, [limits.NO_THREAD_RECURSION])
                self.assertEqual(sys.getrecursionlimit(), previous)

                seen.clear()
                with self.assertRaises(RuntimeError):
                    call_on_stack(boom)
                self.assertEqual(seen, [limits.NO_THREAD_RECURSION])
                self.assertEqual(sys.getrecursionlimit(), previous)

    def test_invalid_phyx_recursion_matches_threaded(self):
        def probe() -> None:
            call_on_stack(lambda: None)

        with _recursion_env("abc"):
            with self.assertRaises(RuntimeFault) as threaded:
                probe()
            with _no_threads():
                with self.assertRaises(RuntimeFault) as isolated:
                    probe()
        self.assertEqual(str(isolated.exception), str(threaded.exception))
        self.assertEqual(isolated.exception.message, threaded.exception.message)
        self.assertEqual(isolated.exception.hint, threaded.exception.hint)

    def test_memory_error_is_a_fault_other_exceptions_propagate(self):
        def boom() -> None:
            raise MemoryError("boom")

        def other() -> None:
            raise ValueError("kept")

        with _no_threads():
            with self.assertRaises(RuntimeFault) as ctx:
                call_on_stack(boom)
            self.assertIn("ran out of memory", ctx.exception.message)
            with self.assertRaises(ValueError) as kept:
                call_on_stack(other)
            self.assertEqual(str(kept.exception), "kept")

    def test_nested_call_runs_directly_with_the_same_ceiling(self):
        seen: list[int] = []

        def inner() -> None:
            seen.append(sys.getrecursionlimit())

        def outer() -> None:
            seen.append(sys.getrecursionlimit())
            call_on_stack(inner)

        with _no_threads():
            call_on_stack(outer)
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0], seen[1])

    def test_bukd_library_works(self):
        out = io.StringIO()
        with _no_threads():
            for treewalk in (False, True):
                out.seek(0)
                out.truncate(0)
                run_source(CAST_SRC, stdout=out, treewalk=treewalk)
                self.assertEqual(out.getvalue(), "əixiww\n0a\n", treewalk)

    def test_importing_limits_does_not_import_ctypes(self):
        code = f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nimport phyx.limits\nprint('ctypes' in sys.modules)\n"
        proc = subprocess.run(
            [sys.executable, "-I", "-c", code],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        text = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, text)
        self.assertEqual(proc.stdout.strip(), "False", text)
