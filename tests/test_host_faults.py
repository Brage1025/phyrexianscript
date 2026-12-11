"""Host faults that must stay Phyrexian: Ctrl-C, memory, and nesting."""

from __future__ import annotations

import contextlib
import ctypes
import io
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from ctypes import wintypes
from pathlib import Path

from phyx.cli import main

ROOT = Path(__file__).resolve().parent.parent
EQ = "\u01c6'ynpp"
# The print sits in the loop, so the first line of output means the body is running.
# The word must not appear in the REPL banner, which says "start".
SPIN = f'^baxu\u03c6-1-1-{EQ}:\n    !"spinning".\n'
# Measured on 3.14 with the default recursion ceiling of 1000: nested ``ba``
# overflows the parser at 248, and a ``ťewn`` / ``babg`` chain overflows lint
# at 1000 and ``dis`` at 246. These sit above that, with room for 3.11–3.13.
# ``run`` compiles on a 16384 ceiling, so those commands lower PHYX_RECURSION
# to 1000 and the same sources overflow there too.
NEST_IFS = 300
NEST_CHAIN = 1500
RUN_RECURSION = "1000"
MEMORY = textwrap.dedent(
    """\
    ^"ab"-t-\u0163\u0259''.
    ^a\u03c7\u0259w'-i-dl-21-ron\u0263:
        ^t-t-babg-t-\u0163\u0259''.
    !t-samk.
    """
)
MEMORY_CAUGHT = textwrap.dedent(
    """\
    ^"ab"-t-\u0163\u0259''.
    ^baqilx:
        ^a\u03c7\u0259w'-i-dl-21-ron\u0263:
            ^t-t-babg-t-\u0163\u0259''.
    ^qit:
        !"caught".
    """
)


def _env(treewalk: bool | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("PHYX_TREEWALK", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    if treewalk:
        env["PHYX_TREEWALK"] = "1"
    return env


def _cli(
    args: list[str],
    src: str | None = None,
    stdin: str | None = None,
    recursion: str | None = None,
):
    """Run one phyx command in this process.

    A fresh interpreter per command was most of the suite time. The command
    still goes through ``main``, so a traceback fails the test the same way.
    """
    previous_recursion = os.environ.get("PHYX_RECURSION")
    previous_tree = os.environ.get("PHYX_TREEWALK")
    os.environ.pop("PHYX_TREEWALK", None)
    if recursion is None:
        os.environ.pop("PHYX_RECURSION", None)
    else:
        os.environ["PHYX_RECURSION"] = recursion
    out, err = io.StringIO(), io.StringIO()
    old_in = sys.stdin
    try:
        with tempfile.TemporaryDirectory() as td:
            argv = list(args)
            if src is not None:
                path = Path(td) / "prog.phyx"
                path.write_text(src, encoding="utf-8", newline="\n")
                argv.append(str(path))
            if stdin is not None:
                sys.stdin = io.StringIO(stdin)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(argv)
    finally:
        sys.stdin = old_in
        if previous_recursion is None:
            os.environ.pop("PHYX_RECURSION", None)
        else:
            os.environ["PHYX_RECURSION"] = previous_recursion
        if previous_tree is None:
            os.environ.pop("PHYX_TREEWALK", None)
        else:
            os.environ["PHYX_TREEWALK"] = previous_tree
    return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())


# CTRL_BREAK_EVENT arrives as SIGBREAK. The default action does not raise
# KeyboardInterrupt, so the child installs that handler itself. It is started
# in a new process group; the event goes to that group and not to this one.
_WIN_SIGBREAK_BOOT = (
    "import signal, sys; "
    "signal.signal(signal.SIGBREAK, signal.default_int_handler); "
    "from phyx.cli import main; "
    "raise SystemExit(main(sys.argv[1:]))"
)


def _popen_phyx(
    args: list[str],
    treewalk: bool | None = None,
    stdin: int | None = None,
) -> subprocess.Popen[bytes]:
    """Start one phyx child.

    Windows uses the SIGBREAK bootstrap and ``CREATE_NEW_PROCESS_GROUP``.
    Other platforms use ``python -m phyx`` and are signalled with SIGINT.
    ``stdin=None`` inherits, which is what the POSIX calls did.
    """
    if sys.platform == "win32":
        return subprocess.Popen(
            [sys.executable, "-c", _WIN_SIGBREAK_BOOT, *args],
            cwd=ROOT,
            env=_env(treewalk),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=stdin,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    return subprocess.Popen(
        [sys.executable, "-m", "phyx", *args],
        cwd=ROOT,
        env=_env(treewalk),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=stdin,
    )


class InterruptTests(unittest.TestCase):
    def test_sigint_stops_both_engines(self):
        for treewalk in (False, True):
            with self.subTest(treewalk=treewalk):
                proc = _popen_phyx(["-c", SPIN], treewalk=treewalk)
                try:
                    if not _signal_on_line(proc, b"spinning"):
                        proc.kill()
                        self.fail("program did not print spinning")
                    out, err = proc.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    out, err = proc.communicate()
                    self.fail(f"still running after SIGINT\n{out!r}\n{err!r}")
                text = out.decode("utf-8", "replace") + err.decode("utf-8", "replace")
                self.assertEqual(proc.returncode, 130, text)
                self.assertIn("stopped", text)
                self.assertNotIn("Traceback", text)

    def test_repl_survives_sigint_and_keeps_going(self):
        proc = _popen_phyx(["repl"], stdin=subprocess.PIPE)
        assert proc.stdin is not None and proc.stdout is not None
        try:
            proc.stdin.write((SPIN + "\n").encode())
            proc.stdin.flush()
            if not _signal_on_line(proc, b"spinning"):
                proc.kill()
                self.fail("repl did not print spinning")
            proc.stdin.write(b'!"after".\n.quit\n')
            proc.stdin.flush()
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            self.fail(f"repl did not return after SIGINT\n{out!r}\n{err!r}")
        text = out.decode("utf-8", "replace") + err.decode("utf-8", "replace")
        self.assertEqual(proc.returncode, 0, text)
        self.assertIn("after", text)
        self.assertNotIn("Traceback", text)

    def test_join_interrupt_stops_the_worker(self):
        import ctypes

        from phyx.limits import call_on_stack

        finished = threading.Event()
        main_id = threading.get_ident()

        def spin() -> None:
            try:
                while True:
                    # An empty ``pass`` loop does not take an async exception
                    # on Python 3.11 or 3.12. A short sleep does, on 3.11–3.13.
                    time.sleep(0.001)
            finally:
                finished.set()

        def poke() -> None:
            time.sleep(0.3)
            api = ctypes.pythonapi.PyThreadState_SetAsyncExc
            api.argtypes = (ctypes.c_ulong, ctypes.py_object)
            api.restype = ctypes.c_int
            api(ctypes.c_ulong(main_id), ctypes.py_object(KeyboardInterrupt))

        threading.Thread(target=poke, daemon=True).start()
        with self.assertRaises(KeyboardInterrupt):
            call_on_stack(spin)
        self.assertTrue(finished.wait(2), "the worker was still running")

    def test_real_sigint_stops_the_ticking_worker(self):
        """A real SIGINT must stop the worker, not only the waiting thread.

        On Python 3.11 and 3.12 ``Thread.is_alive`` is false right after
        ``join`` is interrupted, while the worker is still running. Skipping
        the inject in that case leaves the worker ticking behind the caller.
        """
        from phyx.limits import call_on_stack

        ticks = {"n": 0}

        def spin() -> None:
            while True:
                ticks["n"] += 1
                time.sleep(0.001)

        timer = threading.Timer(0.3, _raise_interrupt)
        timer.daemon = True
        timer.start()
        try:
            with self.assertRaises(KeyboardInterrupt):
                call_on_stack(spin)
            self.assertGreater(ticks["n"], 0)
            deadline = time.monotonic() + 1.0
            while time.monotonic() < deadline:
                seen = ticks["n"]
                time.sleep(0.05)
                if ticks["n"] == seen:
                    break
            else:
                self.fail(f"counter still increasing ({ticks['n']})")
            names = [thread.name for thread in threading.enumerate()]
            self.assertNotIn("phyx", names)
        finally:
            timer.cancel()


# Linux enforces RLIMIT_AS. Windows uses a Job Object. macOS accepts
# RLIMIT_AS and does not enforce it, so the check is skipped there.
MEMORY_LIMIT_SKIP = (
    "no enforced process memory limit on this platform: Linux enforces RLIMIT_AS, "
    "Windows uses a Job Object, and macOS does not enforce RLIMIT_AS"
)
_JOB_MEMORY_BYTES = 256 * 1024 * 1024
_JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x100
_JOBOBJECT_EXTENDED_LIMIT_INFORMATION = 9


def _rlimit_as_enforced() -> bool:
    if not sys.platform.startswith("linux"):
        return False
    try:
        import resource
    except ImportError:
        return False
    return hasattr(resource, "RLIMIT_AS")


def _memory_limit_enforced() -> bool:
    """True where a child can be held to a hard memory cap."""
    return sys.platform == "win32" or _rlimit_as_enforced()


class _JobObjectBasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class _JobObjectExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JobObjectBasicLimitInformation),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _run_in_memory_job(flag: str, source: str, timeout: float) -> subprocess.CompletedProcess[str]:
    """Run the memory child inside a 256 MiB Windows Job Object.

    The job handle is closed in a finally. ``Popen`` owns the process handle.
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    info = _JobObjectExtendedLimitInformation()
    info.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_PROCESS_MEMORY
    info.ProcessMemoryLimit = _JOB_MEMORY_BYTES
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    proc: subprocess.Popen[bytes] | None = None
    try:
        if not kernel32.SetInformationJobObject(
            job,
            _JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        child = textwrap.dedent(
            """\
            import sys
            if sys.argv[1] == "1":
                import os
                os.environ["PHYX_TREEWALK"] = "1"
            from phyx.cli import main
            raise SystemExit(main(["-c", sys.argv[2]]))
            """
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", child, flag, source],
            cwd=ROOT,
            env=_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
        )
        if not kernel32.AssignProcessToJobObject(job, proc._handle):
            raise ctypes.WinError(ctypes.get_last_error())
        out, err = proc.communicate(timeout=timeout)
        return subprocess.CompletedProcess(
            proc.args,
            proc.returncode,
            out.decode("utf-8", "replace"),
            err.decode("utf-8", "replace"),
        )
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.communicate()
        kernel32.CloseHandle(job)


class MemoryTests(unittest.TestCase):
    @unittest.skipUnless(_memory_limit_enforced(), MEMORY_LIMIT_SKIP)
    def test_out_of_memory_is_a_fault_on_both_engines(self):
        if sys.platform == "win32":
            for flag in ("0", "1"):
                with self.subTest(treewalk=flag):
                    proc = _run_in_memory_job(flag, MEMORY, timeout=30)
                    text = proc.stdout + proc.stderr
                    self.assertEqual(proc.returncode, 1, text)
                    self.assertIn("the program ran out of memory", text)
                    self.assertIn("[runtime]", text)
                    self.assertIn("line 3", text)
                    self.assertIn("text", text)
                    self.assertIn("list", text)
                    self.assertIn("number", text)
                    self.assertNotIn("Traceback", text)
                    self.assertNotIn("MemoryError", text)
            return
        child = textwrap.dedent(
            """\
            import resource, sys
            cap = 256 * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
            if sys.argv[1] == "1":
                import os
                os.environ["PHYX_TREEWALK"] = "1"
            from phyx.cli import main
            raise SystemExit(main(["-c", sys.argv[2]]))
            """
        )
        for flag in ("0", "1"):
            with self.subTest(treewalk=flag):
                proc = subprocess.run(
                    [sys.executable, "-c", child, flag, MEMORY],
                    cwd=ROOT,
                    env=_env(),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                text = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 1, text)
                self.assertIn("the program ran out of memory", text)
                self.assertIn("[runtime]", text)
                self.assertIn("line 3", text)
                self.assertIn("text", text)
                self.assertIn("list", text)
                self.assertIn("number", text)
                self.assertNotIn("Traceback", text)
                self.assertNotIn("MemoryError", text)

    @unittest.skipUnless(_memory_limit_enforced(), MEMORY_LIMIT_SKIP)
    def test_handler_can_catch_out_of_memory(self):
        if sys.platform == "win32":
            for flag in ("0", "1"):
                with self.subTest(treewalk=flag):
                    proc = _run_in_memory_job(flag, MEMORY_CAUGHT, timeout=30)
                    text = proc.stdout + proc.stderr
                    self.assertEqual(proc.returncode, 0, text)
                    self.assertIn("caught", text)
                    self.assertNotIn("Traceback", text)
            return
        child = textwrap.dedent(
            """\
            import resource, sys
            cap = 256 * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
            if sys.argv[1] == "1":
                import os
                os.environ["PHYX_TREEWALK"] = "1"
            from phyx.cli import main
            raise SystemExit(main(["-c", sys.argv[2]]))
            """
        )
        for flag in ("0", "1"):
            with self.subTest(treewalk=flag):
                proc = subprocess.run(
                    [sys.executable, "-c", child, flag, MEMORY_CAUGHT],
                    cwd=ROOT,
                    env=_env(),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                text = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 0, text)
                self.assertIn("caught", text)
                self.assertNotIn("Traceback", text)

    def test_memory_error_on_the_program_thread_is_a_fault(self):
        from phyx.errors import RuntimeFault
        from phyx.limits import call_on_stack, memory_fault

        def boom() -> None:
            raise MemoryError("boom")

        with self.assertRaises(RuntimeFault) as ctx:
            call_on_stack(boom)
        self.assertIn("ran out of memory", str(ctx.exception))
        self.assertIsNone(ctx.exception.line)
        self.assertIn("text", ctx.exception.hint)
        self.assertEqual(memory_fault(4).line, 4)
        self.assertIsNone(memory_fault(0).line)


def _raise_interrupt() -> None:
    """Interrupt this process from the timer thread.

    POSIX keeps ``os.kill`` of SIGINT. On Windows that call is not a console
    signal; ``raise_signal`` raises KeyboardInterrupt on the main thread.
    """
    if sys.platform == "win32":
        signal.raise_signal(signal.SIGINT)
    else:
        os.kill(os.getpid(), signal.SIGINT)


def _signal_on_line(proc: subprocess.Popen[bytes], needle: bytes) -> bool:
    """Signal the child once ``needle`` shows up on its stdout.

    POSIX sends SIGINT. Windows sends CTRL_BREAK_EVENT to the child's process
    group, which does not include the test runner.
    """
    assert proc.stdout is not None
    signum = signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGINT
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if needle in proc.stdout.readline():
            proc.send_signal(signum)
            return True
    return False


def _nested_ifs(n: int) -> str:
    src = "\n".join("    " * i + f"^ba-1-1-{EQ}:" for i in range(n))
    return src + "\n" + "    " * n + "!1.\n"


def _nested_lists(n: int) -> str:
    return "!1-" + "1-\u0165ewn-" * n + "samk.\n"


def _nested_adds(n: int) -> str:
    return "!1-" + "1-babg-" * n + "0-babg.\n"


class NestingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ifs = _nested_ifs(NEST_IFS)
        cls.lists = _nested_lists(NEST_CHAIN)
        cls.adds = _nested_adds(NEST_CHAIN)

    def test_deep_source_is_a_grammar_fault(self):
        cases = {
            "ifs": (self.ifs, ("run", "check", "lint", "dis")),
            "lists": (self.lists, ("run", "lint", "dis")),
            "adds": (self.adds, ("run", "lint", "dis")),
        }
        for name, (src, commands) in cases.items():
            for command in commands:
                with self.subTest(name=name, command=command):
                    recursion = RUN_RECURSION if command == "run" and name != "ifs" else None
                    proc = _cli([command], src, recursion=recursion)
                    text = proc.stdout + proc.stderr
                    self.assertEqual(proc.returncode, 1, text)
                    self.assertIn("[grammar]", text)
                    self.assertIn("this program is nested too deeply", text)
                    self.assertIn("line 1", text)
                    self.assertNotIn("Traceback", text)
            with self.subTest(name=name, command="repl"):
                recursion = None if name == "ifs" else RUN_RECURSION
                proc = _cli(
                    ["repl"],
                    stdin=src + '\n!"ok".\n.quit\n',
                    recursion=recursion,
                )
                text = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 0, text)
                self.assertIn("[grammar]", text)
                self.assertIn("this program is nested too deeply", text)
                self.assertIn("ok", text)
                self.assertNotIn("Traceback", text)

    def test_flat_commands_do_not_traceback(self):
        for src in (self.lists, self.adds):
            for command in ("check", "fmt"):
                with self.subTest(command=command):
                    proc = _cli([command], src)
                    text = proc.stdout + proc.stderr
                    self.assertNotIn("Traceback", text)
                    self.assertEqual(proc.returncode, 0, text)
        proc = _cli(["fmt"], self.ifs)
        self.assertNotIn("Traceback", proc.stdout + proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_deep_value_is_a_runtime_fault(self):
        from tests.test_engine_parity import assertParity, run_both

        source = (
            "^1-1-\u0165ewn-xs-\u0163\u0259''.\n"
            "^a\u03c7\u0259w'-i-dl-5000-ron\u0263:\n"
            "    ^xs-1-\u0165ewn-xs-\u0163\u0259''.\n"
            "!xs.\n"
        )
        compiled, walked = run_both(source)
        for result in (compiled, walked):
            self.assertEqual(
                result[1],
                ("RuntimeFault", "this value is nested too deeply", 4, "a list or book this deep cannot be shown or compared"),
                result,
            )
        assertParity(source)
        equal = source.replace("!xs.", f"!xs-xs-{EQ}.")
        compiled, walked = run_both(equal)
        for result in (compiled, walked):
            self.assertEqual(result[1][0], "RuntimeFault", result)
            self.assertEqual(result[1][1], "this value is nested too deeply", result)
        assertParity(equal)


if __name__ == "__main__":
    unittest.main()
