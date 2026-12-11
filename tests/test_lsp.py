import contextlib
import io
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import phyx.lsp as lsp
from phyx.lsp import (
    Server,
    _lint_code_span,
    _lookup_column,
    _lsp_range,
    _name_range,
    _read_message,
    _uri_to_path,
    _write_message,
    abilities_in,
    completions_for,
    definition_at,
    diagnostics_for,
    hover_at,
    serve,
    token_at,
)
from phyx.scaffold import create

ROOT = Path(__file__).resolve().parents[1]
ADD = "^ťe-a-b-addtwo:\n    ^lo-a-b-babg-'iţpənn.\n"


class LspHelperTests(unittest.TestCase):
    def test_completions_include_lexicon_and_ability(self):
        src = "^ťe-n-fib:\n    ^lo-n-'iţpənn.\n!5-fib.\n"
        labels = {item["label"] for item in completions_for(src)}
        self.assertIn("ba", labels)
        self.assertIn("babg", labels)
        self.assertIn("əxbytp", labels)
        self.assertIn("fib", labels)

    def test_jump_to_te(self):
        src = "^ťe-n-fib:\n    ^lo-n-'iţpənn.\n!5-fib.\n"
        # Cursor on the call ``fib`` in ``!5-fib.``
        loc = definition_at(src, 2, 3)
        # ``fib`` is the name token on ``^ťe-n-fib:``, code points 6 through 9.
        self.assertEqual(loc, (None, 1, 6))

    def test_hover_verb(self):
        src = "!1-2-babg.\n"
        text = hover_at(src, 0, 5)
        self.assertIsNotNone(text)
        self.assertIn("babg", text)
        self.assertIn("add", text)

    def test_token_at_word(self):
        tok = token_at("!1-2-babg.\n", 0, 5)
        self.assertIsNotNone(tok)
        self.assertEqual(tok.value, "babg")

    def test_ability_from_bukð(self):
        folder = Path(tempfile.mkdtemp())
        create("greet", directory=folder)
        test = (folder / "test_greet.phyx").read_text(encoding="utf-8")
        abilities = abilities_in(test, base_dir=folder, origin=folder / "test_greet.phyx")
        self.assertIn("greet", abilities)
        path, line, column = abilities["greet"]
        self.assertEqual(path, (folder / "greet.phyx").resolve())
        self.assertGreaterEqual(line, 1)
        # ``^ťe-n-greet:`` — the name starts at code point 6.
        self.assertEqual(column, 6)


class LspProtocolTests(unittest.TestCase):
    def test_initialize_and_completion(self):
        server = Server()
        init = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {},
            }
        )
        self.assertIn("completionProvider", init["result"]["capabilities"])
        server.handle(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {
                    "textDocument": {
                        "uri": "file:///tmp/x.phyx",
                        "text": "^ťe-n-fib:\n    ^lo-n-'iţpənn.\n!5-fib.\n",
                    }
                },
            }
        )
        reply = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "textDocument/completion",
                "params": {
                    "textDocument": {"uri": "file:///tmp/x.phyx"},
                    "position": {"line": 2, "character": 3},
                },
            }
        )
        labels = {item["label"] for item in reply["result"]}
        self.assertIn("fib", labels)
        self.assertIn("ťe", labels)

    def test_content_length_roundtrip(self):
        from phyx.lsp import _read_message, _write_message

        payload = {"jsonrpc": "2.0", "id": 1, "method": "shutdown"}
        buf = io.BytesIO()
        _write_message(buf, payload)
        buf.seek(0)
        got = _read_message(buf)
        self.assertEqual(got["method"], "shutdown")


def _initialize(msg_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "method": "initialize", "params": {}}


def _did_open(uri: str, text: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "method": "textDocument/didOpen",
        "params": {"textDocument": {"uri": uri, "languageId": "phyx", "version": 1, "text": text}},
    }


def _did_change(uri: str, text: str, version: int = 2) -> dict:
    return {
        "jsonrpc": "2.0",
        "method": "textDocument/didChange",
        "params": {
            "textDocument": {"uri": uri, "version": version},
            "contentChanges": [{"text": text}],
        },
    }


def _did_close(uri: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "method": "textDocument/didClose",
        "params": {"textDocument": {"uri": uri}},
    }


def _run_server(messages: list[dict]) -> tuple[int, list[dict], str, str]:
    """Drive ``Server.serve`` over Content-Length framing. Returns code, replies, stderr, stdout."""
    server = Server()
    inp = io.BytesIO()
    for message in messages:
        _write_message(inp, message)
    inp.seek(0)
    out = io.BytesIO()
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = server.serve(inp, out)
    out.seek(0)
    replies: list[dict] = []
    while True:
        message = _read_message(out)
        if message is None:
            break
        replies.append(message)
    return code, replies, stderr.getvalue(), stdout.getvalue()


def _published(replies: list[dict]) -> list[dict]:
    return [message["params"] for message in replies if message.get("method") == "textDocument/publishDiagnostics"]


class LspDiagnosticsTests(unittest.TestCase):
    def test_open_change_and_close_publish_diagnostics(self):
        uri = "file:///tmp/fault.phyx"
        code, replies, stderr, stdout = _run_server(
            [
                _initialize(),
                _did_open(uri, "@\n"),
                _did_change(uri, "!1.\n"),
                _did_close(uri),
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, "")
        published = _published(replies)
        self.assertEqual(len(published), 3)
        self.assertEqual(published[0]["uri"], uri)
        self.assertEqual(len(published[0]["diagnostics"]), 1)
        fault = published[0]["diagnostics"][0]
        self.assertEqual(fault["severity"], 1)
        self.assertEqual(fault["source"], "phyx")
        self.assertIn("@", fault["message"])
        self.assertNotIn("code", fault)
        self.assertEqual(published[1]["diagnostics"], [])
        self.assertEqual(published[1]["uri"], uri)
        self.assertEqual(published[2]["diagnostics"], [])
        self.assertEqual(published[2]["uri"], uri)
        self.assertEqual(replies[0]["id"], 1)
        self.assertEqual(replies[0]["result"]["capabilities"]["textDocumentSync"], 1)

    def test_utf16_column_after_an_astral_character(self):
        # !"😀😀"@ — @ is after two emoji. Each emoji is one code point and two UTF-16 units.
        # Code points: ! " 😀 😀 " @
        # Indexes:     0 1 2  3  4 5
        # A code-point column would be 5. The 1-based lexer column is 6. LSP wants UTF-16: 7.
        source = '!"\U0001f600\U0001f600"@\n'
        line = source.split("\n")[0]
        self.assertEqual(line.index("@"), 5)
        uri = "file:///tmp/astral.phyx"
        _code, replies, stderr, stdout = _run_server([_initialize(), _did_open(uri, source)])
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, "")
        published = _published(replies)
        self.assertEqual(len(published), 1)
        diag = published[0]["diagnostics"][0]
        self.assertEqual(diag["range"]["start"]["line"], 0)
        self.assertEqual(diag["range"]["start"]["character"], 7)
        self.assertEqual(diag["range"]["end"]["line"], 0)
        self.assertEqual(diag["range"]["end"]["character"], 8)
        self.assertEqual(diag["severity"], 1)
        self.assertEqual(diag["source"], "phyx")

    def test_imported_cast_arity(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cast dir"
            folder.mkdir()
            (folder / "add.phyx").write_text(ADD, encoding="utf-8", newline="\n")
            uri = (folder / "main.phyx").as_uri()
            self.assertIn("%20", uri)
            if sys.platform == "win32":
                self.assertRegex(uri, r"^file:///[A-Za-z]:/")
            short = '^lo-"add.phyx"-bukð.\n!1-addtwo.\n'
            full = '^lo-"add.phyx"-bukð.\n!1-2-addtwo.\n'
            code, replies, stderr, stdout = _run_server(
                [_initialize(), _did_open(uri, short), _did_change(uri, full, version=2)]
            )
            self.assertEqual(code, 0, stderr)
            self.assertEqual(stdout, "")
            published = _published(replies)
            self.assertEqual(len(published), 2)
            self.assertEqual(len(published[0]["diagnostics"]), 1)
            note = published[0]["diagnostics"][0]
            self.assertEqual(note["severity"], 2)
            self.assertEqual(note["source"], "phyx")
            self.assertIn("wants 2", note["message"])
            self.assertEqual(note["range"]["start"]["line"], 1)
            self.assertEqual(published[1]["diagnostics"], [])
            if sys.platform == "win32":
                encoded = "file:///" + uri.removeprefix("file:///").replace(":", "%3A", 1)
                self.assertIn("%3A", encoded)
                _code, encoded_replies, encoded_err, encoded_out = _run_server([_initialize(), _did_open(encoded, short)])
                self.assertEqual(encoded_err, "")
                self.assertEqual(encoded_out, "")
                encoded_published = _published(encoded_replies)
                self.assertEqual(len(encoded_published), 1)
                self.assertIn("wants 2", encoded_published[0]["diagnostics"][0]["message"])

    def test_untitled_uri_publishes_and_does_not_need_a_file(self):
        uri = "untitled:Untitled-1"
        code, replies, stderr, stdout = _run_server([_initialize(), _did_open(uri, "@\n")])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, "")
        published = _published(replies)
        self.assertEqual(len(published), 1)
        self.assertEqual(published[0]["uri"], uri)
        self.assertEqual(published[0]["diagnostics"][0]["severity"], 1)
        valid = '^lo-"phyx-lsp-missing-cast-9f3a.phyx"-bukð.\n!1.\n'
        _code, replies, stderr, stdout = _run_server([_initialize(), _did_open(uri, valid)])
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, "")
        self.assertEqual(_published(replies)[0]["diagnostics"], [])

    def test_untitled_does_not_import_from_the_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "add.phyx").write_text(ADD, encoding="utf-8", newline="\n")
            short = '^lo-"add.phyx"-bukð.\n!1-addtwo.\n'
            with contextlib.chdir(folder):
                _code, replies, stderr, stdout = _run_server([_initialize(), _did_open("untitled:Untitled-1", short)])
            self.assertEqual(stderr, "")
            self.assertEqual(stdout, "")
            self.assertEqual(_published(replies)[0]["diagnostics"], [])

    def test_diagnostics_failure_publishes_empty_and_keeps_serving(self):
        def boom(*_args, **_kwargs):
            raise RuntimeError("boom")

        uri = "untitled:Untitled-1"
        with patch("phyx.lsp.diagnostics_for", boom):
            code, replies, stderr, stdout = _run_server(
                [
                    _initialize(),
                    _did_open(uri, "!1-2-babg.\n"),
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "textDocument/hover",
                        "params": {
                            "textDocument": {"uri": uri},
                            "position": {"line": 0, "character": 5},
                        },
                    },
                ]
            )
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr.count("\n"), 1)
        self.assertIn("diagnostics failed", stderr)
        self.assertIn("boom", stderr)
        published = _published(replies)
        self.assertEqual(len(published), 1)
        self.assertEqual(published[0]["uri"], uri)
        self.assertEqual(published[0]["diagnostics"], [])
        hover = [message for message in replies if message.get("id") == 2]
        self.assertEqual(len(hover), 1)
        self.assertIn("result", hover[0])
        self.assertIsNotNone(hover[0]["result"])

    def test_shipped_example_has_no_diagnostics(self):
        path = ROOT / "examples" / "01_welcome.phyx"
        text = path.read_text(encoding="utf-8")
        uri = path.as_uri()
        code, replies, stderr, stdout = _run_server([_initialize(), _did_open(uri, text)])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, "")
        published = _published(replies)
        self.assertEqual(len(published), 1)
        self.assertEqual(published[0]["uri"], uri)
        self.assertEqual(published[0]["diagnostics"], [])

    def test_five_thousand_lines_publish_quickly(self):
        source = "!1.\n" * 5000
        self.assertEqual(source.count("\n"), 5000)
        started = time.perf_counter()
        diagnostics = diagnostics_for(source)
        payload = {
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": "file:///big.phyx", "diagnostics": diagnostics},
        }
        buf = io.BytesIO()
        _write_message(buf, payload)
        elapsed = time.perf_counter() - started
        self.assertEqual(diagnostics, [])
        self.assertGreater(buf.tell(), 0)
        # A hang guard, not the 50 ms budget. The measured time is reported by hand.
        self.assertLess(elapsed, 5)


ADDTWO = "^ťe-a-b-addtwo:\n    ^lo-a-b-babg-'iţpənn.\n"
# !"😀😀😀😀😀"-babg.  — b is code point 9 and UTF-16 column 14.
BABG_AFTER_EMOJI = '!"\U0001f600\U0001f600\U0001f600\U0001f600\U0001f600"-babg.'
# !"😀😀😀😀"-fib.  — f is code point 8 and UTF-16 column 12.
FIB_AFTER_EMOJI = '!"\U0001f600\U0001f600\U0001f600\U0001f600"-fib.'


def _utf16(line: str, index: int) -> int:
    return len(line[:index].encode("utf-16-le")) // 2


class LspColumnTests(unittest.TestCase):
    def test_lint_warning_covers_the_line_text(self):
        # Four leading spaces, three trailing spaces. The note is the short call.
        call = "    !1-addtwo.   "
        diagnostics = diagnostics_for(ADDTWO + call + "\n")
        self.assertEqual(len(diagnostics), 1)
        span = diagnostics[0]["range"]
        self.assertEqual(span["start"]["line"], 2)
        self.assertEqual(span["end"]["line"], 2)
        self.assertEqual(span["start"]["character"], 4)
        self.assertEqual(span["end"]["character"], 14)
        self.assertEqual(diagnostics[0]["severity"], 2)

    def test_lint_warning_emoji_in_a_text_literal_is_utf16(self):
        #    !"😀"-addtwo.
        # Content starts at code point 4. The emoji is one scalar and two UTF-16 units,
        # so the end column is 17, not the code-point length 16.
        call = '    !"\U0001f600"-addtwo.'
        self.assertEqual(_utf16(call, len(call.rstrip())), 17)
        diagnostics = diagnostics_for(ADDTWO + call + "\n")
        self.assertEqual(len(diagnostics), 1)
        span = diagnostics[0]["range"]
        self.assertEqual(span["start"]["line"], 2)
        self.assertEqual(span["start"]["character"], 4)
        self.assertEqual(span["end"]["character"], 17)
        self.assertIn("wants 2", diagnostics[0]["message"])

    def test_lint_span_on_a_blank_line_is_one_character(self):
        # A lint note is attached to a sentence, so it does not land on a blank line.
        self.assertEqual(_lint_code_span("\n", 0, ascii_mode=False), (0, 1))
        self.assertEqual(_lint_code_span("   \t  \r\n", 0, ascii_mode=False), (0, 1))
        self.assertEqual(_lint_code_span("    !1-addtwo.   \r\n", 0, ascii_mode=False), (4, 14))

    def test_parse_error_stays_one_character_wide(self):
        diagnostics = diagnostics_for("@\n")
        self.assertEqual(diagnostics[0]["severity"], 1)
        self.assertEqual(diagnostics[0]["range"]["start"]["character"], 0)
        self.assertEqual(diagnostics[0]["range"]["end"]["character"], 1)

    def test_hover_word_after_an_emoji(self):
        column = _utf16(BABG_AFTER_EMOJI, BABG_AFTER_EMOJI.index("b"))
        self.assertEqual(column, 14)
        text = hover_at(BABG_AFTER_EMOJI + "\n", 0, column)
        self.assertIsNotNone(text)
        self.assertIn("babg", text)
        self.assertIn("add", text)
        before = hover_at(BABG_AFTER_EMOJI + "\n", 0, 0)
        self.assertIn("exclamation", before)

    def test_definition_after_an_emoji_and_its_range(self):
        # fib is used after four emoji. The ťe line has an astral letter (U+1D400,
        # two UTF-16 units) before the name, so the name's UTF-16 columns are 7 and 10,
        # not the code-point columns 6 and 9.
        src = "^ťe-\U0001d400-fib:\n    ^lo-\U0001d400-'iţpənn.\n" + FIB_AFTER_EMOJI + "\n"
        column = _utf16(FIB_AFTER_EMOJI, FIB_AFTER_EMOJI.index("f"))
        self.assertEqual(column, 12)
        uri = "file:///tmp/fib.phyx"
        server = Server()
        server.handle(_did_open(uri, src))
        reply = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "textDocument/definition",
                "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": column}},
            }
        )
        loc = reply["result"]
        self.assertIsNotNone(loc)
        self.assertEqual(loc["range"]["start"]["line"], 0)
        self.assertEqual(loc["range"]["start"]["character"], 7)
        self.assertEqual(loc["range"]["end"]["character"], 10)
        direct = definition_at(src, 2, column)
        self.assertEqual(direct, (None, 1, 6))

    def test_definition_range_converts_a_leading_emoji(self):
        # 😀^ťe-n-fib: does not parse, so definition cannot return it. The range the
        # server sends is _lsp_range of code points 0 and 1, which is UTF-16 0 and 2.
        line = "\U0001f600^ťe-n-fib:"
        span = _lsp_range(line + "\n", 0, 0, 1, ascii_mode=False)
        self.assertEqual(span["start"]["character"], 0)
        self.assertEqual(span["end"]["character"], 2)

    def test_completion_is_not_column_sensitive(self):
        uri = "file:///tmp/complete.phyx"
        text = BABG_AFTER_EMOJI + "\n"
        server = Server()
        server.handle(_did_open(uri, text))

        def labels(character: int) -> set[str]:
            reply = server.handle(
                {
                    "jsonrpc": "2.0",
                    "id": character,
                    "method": "textDocument/completion",
                    "params": {
                        "textDocument": {"uri": uri},
                        "position": {"line": 0, "character": character},
                    },
                }
            )
            self.assertNotIn("error", reply)
            return {item["label"] for item in reply["result"]}

        after = labels(_utf16(BABG_AFTER_EMOJI, BABG_AFTER_EMOJI.index("b")))
        self.assertEqual(after, labels(0))
        self.assertEqual(after, labels(10_000))
        self.assertIn("babg", after)
        reply = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "textDocument/completion",
                "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}},
            }
        )
        self.assertTrue(all("textEdit" not in item for item in reply["result"]))

    def test_column_past_the_end_is_clamped(self):
        src = "!1-2-babg.\n"
        end = len("!1-2-babg.")
        self.assertIsNone(hover_at(src, 0, 10_000))
        self.assertEqual(hover_at(src, 0, 10_000), hover_at(src, 0, end))
        self.assertIsNone(definition_at(src, 0, 10_000))
        uri = "file:///tmp/clamp.phyx"
        server = Server()
        server.handle(_did_open(uri, "^ťe-n-fib:\n    ^lo-n-'iţpənn.\n!5-fib.\n"))
        reply = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "textDocument/hover",
                "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": 10_000}},
            }
        )
        self.assertIn("result", reply)

    def test_decomposed_sequence_before_the_word(self):
        # "e" + U+0301 before babg. One combiner still overlaps the word if the
        # column is read on the NFC line; the separator just before the word does not.
        one = '!"e\u0301"-babg.'
        self.assertEqual(one.index("b"), 6)
        self.assertEqual(one.index("-"), 5)
        # The acute is inside the composed "é", which is NFC index 2. b is NFC index 5.
        self.assertEqual(_lookup_column(one + "\n", 0, one.index("\u0301"), ascii_mode=False), 2)
        self.assertEqual(_lookup_column(one + "\n", 0, one.index("b"), ascii_mode=False), 5)
        word = hover_at(one + "\n", 0, one.index("b"))
        self.assertIsNotNone(word)
        self.assertIn("babg", word)
        sep = hover_at(one + "\n", 0, one.index("-"))
        self.assertIsNotNone(sep)
        self.assertIn("separator", sep)
        self.assertNotIn("babg", sep)
        # Six combiners shift b past the word when the raw column is used as a code point.
        many = '!"' + ("e\u0301" * 6) + '"-babg.'
        self.assertEqual(many.index("b"), 16)
        moved = hover_at(many + "\n", 0, many.index("b"))
        self.assertIsNotNone(moved)
        self.assertIn("babg", moved)


def _definition(uri: str, text: str, line: int, character: int) -> dict:
    server = Server()
    server.handle(_did_open(uri, text))
    reply = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "textDocument/definition",
            "params": {"textDocument": {"uri": uri}, "position": {"line": line, "character": character}},
        }
    )
    return reply["result"]


class DefinitionRangeTests(unittest.TestCase):
    def test_same_buffer_covers_the_name(self):
        # ^ťe-f-g:  — g is code points 6 through 7, and every letter is one UTF-16 unit.
        src = "^ťe-f-g:\n    ^lo-f-'iţpənn.\n!1-g.\n"
        loc = _definition("file:///tmp/same.phyx", src, 2, 3)
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 6})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 7})
        self.assertEqual(definition_at(src, 2, 3), (None, 1, 6))

    def test_bukð_file_covers_the_name(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "lib.phyx").write_text("^ťe-f-g:\n    ^lo-f-'iţpənn.\n", encoding="utf-8", newline="\n")
        src = '!"lib.phyx"-bukð.\n!1-g.\n'
        uri = (folder / "main.phyx").as_uri()
        loc = _definition(uri, src, 1, 3)
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 6})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 7})
        found = definition_at(src, 1, 3, base_dir=folder, origin=folder / "main.phyx")
        self.assertEqual(found[0], (folder / "lib.phyx").resolve())
        self.assertEqual(found[1:], (1, 6))

    def test_indented_te_covers_the_name(self):
        # Four spaces, then ^ťe-f-g: — g is code point 10.
        src = "^ba-əxbytp:\n    ^ťe-f-g:\n        ^lo-f-'iţpənn.\n!1-g.\n"
        loc = _definition("file:///tmp/nested.phyx", src, 3, 3)
        self.assertEqual(loc["range"]["start"], {"line": 1, "character": 10})
        self.assertEqual(loc["range"]["end"], {"line": 1, "character": 11})
        self.assertEqual(definition_at(src, 3, 3), (None, 2, 10))

    def test_ascii_mode_column_is_on_the_transliterated_line(self):
        # TH is two source characters and one letter (θ) after transliteration,
        # so the name starts at code point 8 of the transliterated line, not 9.
        src = "^Te-TH-n-name:\n    ^lo-n-'iTTpEnn.\n!5-name.\n"
        found = definition_at(src, 2, 3, ascii_mode=True)
        self.assertEqual(found, (None, 1, 8))
        span = _lsp_range(src, 0, 8, 12, ascii_mode=True)
        self.assertEqual(span["start"]["character"], 8)
        self.assertEqual(span["end"]["character"], 12)

    def test_nfd_before_the_name_uses_the_nfc_column(self):
        # e + U+0301 becomes é on the line the lexer indexes. fib is code points
        # 6 through 9 there, and é is one UTF-16 unit, so the columns stay 6 and 9.
        src = "^ťe-e\u0301-fib:\n    ^lo-e\u0301-'iţpənn.\n!fib.\n"
        loc = _definition("file:///tmp/nfd.phyx", src, 2, 1)
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 6})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 9})
        self.assertEqual(definition_at(src, 2, 1), (None, 1, 6))

    def test_astral_name_is_two_utf16_units(self):
        # U+1D400 is one code point and two UTF-16 units. The name starts at
        # code point 4 of ^ťe-𝐀: and the range ends two units later.
        name = "\U0001d400"
        src = f"^ťe-{name}:\n    !1.\n!{name}.\n"
        loc = _definition("file:///tmp/astral.phyx", src, 2, 1)
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 4})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 6})
        self.assertEqual(definition_at(src, 2, 1), (None, 1, 4))

    def test_missing_name_token_is_the_first_code_point(self):
        src = "^ťe-f-g:\n"
        missing = _name_range(src, 0, None, ascii_mode=False)
        self.assertEqual(missing["start"]["character"], 0)
        self.assertEqual(missing["end"]["character"], 1)
        astral = "\U0001f600^ťe-f-g:\n"
        off = _name_range(astral, 0, 99, ascii_mode=False)
        self.assertEqual(off["start"]["character"], 0)
        self.assertEqual(off["end"]["character"], 2)


class LspGapTests(unittest.TestCase):
    def test_empty_uri_and_unc_path(self):
        from urllib.parse import unquote, urlparse
        from urllib.request import url2pathname

        self.assertIsNone(_uri_to_path(""))
        uri = "file://server/share/a.phyx"
        with patch.object(lsp.sys, "platform", "win32"):
            self.assertEqual(_uri_to_path(uri), Path("//server/share/a.phyx"))
        with patch.object(lsp.sys, "platform", "linux"):
            parsed = urlparse(uri)
            dropped = Path(url2pathname(unquote(parsed.path)))
            self.assertEqual(_uri_to_path(uri), dropped)
            self.assertNotIn("server", dropped.parts)

    def test_lex_error_and_a_nameless_ability_yield_nothing(self):
        self.assertIsNone(token_at("@\n", 0, 0))
        self.assertEqual(abilities_in("@\n"), {})
        self.assertEqual(abilities_in("^ťe:\n"), {})

    def test_bukð_without_a_string_or_a_missing_file(self):
        folder = Path(tempfile.mkdtemp())
        self.assertEqual(abilities_in("^name-bukð.\n", base_dir=folder), {})
        self.assertEqual(abilities_in('^"no-such-herd-xyz.phyx"-bukð.\n', base_dir=folder), {})

    def test_casting_the_same_file_twice_keeps_one_copy(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "b.phyx").write_text("^ťe-fromb:\n    !1.\n", encoding="utf-8", newline="\n")
        text = '^"b.phyx"-bukð.\n^"b.phyx"-bukð.\n^ťe-froma:\n    !1.\n'
        found = abilities_in(text, base_dir=folder, origin=folder / "a.phyx")
        self.assertEqual(set(found), {"froma", "fromb"})
        self.assertEqual(found["froma"][0], folder / "a.phyx")
        self.assertEqual(found["fromb"][0], (folder / "b.phyx").resolve())

    def test_unreadable_cast_is_skipped(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "bad.phyx").write_bytes(b"\xff\xfe")
        src = '^"bad.phyx"-bukð.\n^ťe-n-local:\n    ^lo-n-\'iţpənn.\n'
        found = abilities_in(src, base_dir=folder, origin=folder / "main.phyx")
        self.assertEqual(set(found), {"local"})

    def test_hover_ignores_numbers_shebangs_and_lines_past_the_end(self):
        self.assertIsNone(hover_at("!1.\n", 0, 1))
        script = "#!/usr/bin/env phyx\n!babg.\n"
        self.assertIsNone(hover_at(script, 0, 0))
        text = hover_at(script, 1, 1)
        self.assertIn("babg", text)
        self.assertIsNone(hover_at("#!/usr/bin/env phyx", 0, 0))
        self.assertIsNone(hover_at("#!/usr/bin/env phyx", 0, 0, ascii_mode=True))
        ascii = hover_at(script, 1, 1, ascii_mode=True)
        self.assertIn("babg", ascii)
        self.assertIsNone(hover_at("!babg.\n", 3, 0))
        self.assertIsNone(definition_at("^ťe-n-f:\n    ^lo-n-'iţpənn.\n!f.\n", 9, 0))

    def test_column_inside_an_astral_character(self):
        line = "!\U0001f600x.\n"
        index = _lookup_column(line, 0, 2, ascii_mode=False)
        self.assertEqual(line[index], "\U0001f600")

    def test_parse_error_hint_is_part_of_the_diagnostic(self):
        diagnostics = diagnostics_for("^xe-1:")
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("does not take a body", diagnostics[0]["message"])
        self.assertIn(" — ", diagnostics[0]["message"])
        self.assertIn("explain ťe", diagnostics[0]["message"])
        self.assertNotIn("code", diagnostics[0])

    def test_untitled_definition_uses_the_buffer_uri(self):
        src = "^ťe-f-g:\n    ^lo-f-'iţpənn.\n!1-g.\n"
        loc = _definition("untitled:Untitled-1", src, 2, 3)
        self.assertEqual(loc["uri"], "untitled:Untitled-1")
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 6})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 7})

    def test_untitled_definition_of_a_cast_file(self):
        folder = Path(tempfile.mkdtemp())
        lib = folder / "lib.phyx"
        lib.write_text("^ťe-f-g:\n    ^lo-f-'iţpənn.\n", encoding="utf-8", newline="\n")
        src = '!"lib.phyx"-bukð.\n!1-g.\n'
        previous = os.environ.get("PHYX_PATH")
        os.environ["PHYX_PATH"] = str(folder)
        try:
            loc = _definition("untitled:Untitled-1", src, 1, 3)
        finally:
            if previous is None:
                os.environ.pop("PHYX_PATH", None)
            else:
                os.environ["PHYX_PATH"] = previous
        self.assertEqual(loc["uri"], lib.resolve().as_uri())
        self.assertEqual(loc["range"]["start"], {"line": 0, "character": 6})
        self.assertEqual(loc["range"]["end"], {"line": 0, "character": 7})

    def test_unreadable_definition_text_is_the_first_code_point(self):
        folder = Path(tempfile.mkdtemp())
        lib = folder / "lib.phyx"
        lib.write_text("^ťe-f-g:\n    ^lo-f-'iţpənn.\n", encoding="utf-8", newline="\n")
        src = '!"lib.phyx"-bukð.\n!1-g.\n'
        real = Path.read_text
        reads = {"n": 0}

        def flaky(self, *args, **kwargs):
            if self.name == "lib.phyx":
                reads["n"] += 1
                if reads["n"] > 2:
                    raise UnicodeError("bad")
            return real(self, *args, **kwargs)

        previous = os.environ.get("PHYX_PATH")
        os.environ["PHYX_PATH"] = str(folder)
        try:
            with patch("pathlib.Path.read_text", flaky):
                loc = _definition("untitled:Untitled-1", src, 1, 3)
        finally:
            if previous is None:
                os.environ.pop("PHYX_PATH", None)
            else:
                os.environ["PHYX_PATH"] = previous
        self.assertGreater(reads["n"], 1)
        self.assertEqual(loc["uri"], lib.resolve().as_uri())
        self.assertEqual(loc["range"]["start"]["character"], 0)
        self.assertEqual(loc["range"]["end"]["character"], 1)

    def test_definition_of_a_non_name_is_null(self):
        uri = "file:///tmp/n.phyx"
        server = Server()
        server.handle(_did_open(uri, "!1.\n"))
        reply = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "textDocument/definition",
                "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 1}},
            }
        )
        self.assertIsNone(reply["result"])

    def test_shutdown_keeps_serving_until_exit(self):
        code, replies, err, _out = _run_server(
            [
                {"jsonrpc": "2.0", "id": 3, "method": "shutdown"},
                _initialize(4),
                {"jsonrpc": "2.0", "method": "exit"},
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertIsNone(replies[0]["result"])
        self.assertEqual(replies[0]["id"], 3)
        self.assertIn("completionProvider", replies[1]["result"]["capabilities"])
        self.assertEqual(replies[1]["id"], 4)

    def test_unknown_method(self):
        code, replies, err, _out = _run_server(
            [
                {"jsonrpc": "2.0", "id": 9, "method": "textDocument/formatting"},
                {"jsonrpc": "2.0", "method": "workspace/didChangeConfiguration"},
                {"jsonrpc": "2.0", "method": "exit"},
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]["error"]["code"], -32601)
        self.assertIn("textDocument/formatting", replies[0]["error"]["message"])

    def test_broken_framing_ends_the_session(self):
        server = Server()
        out = io.BytesIO()
        code = server.serve(io.BytesIO(b"Content-Length: 4\r\n\r\n{{{{"), out)
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), b"")
        inp = io.BytesIO()
        _write_message(inp, _initialize())
        inp.write(b"Content-Length: 0\r\n\r\n")
        inp.seek(0)
        out = io.BytesIO()
        code = server.serve(inp, out)
        self.assertEqual(code, 0)
        out.seek(0)
        reply = _read_message(out)
        self.assertEqual(reply["id"], 1)
        self.assertIsNone(_read_message(out))
        code = server.serve(io.BytesIO(b"Content-Length: 5\r\n\r\n"), io.BytesIO())
        self.assertEqual(code, 0)
        code = server.serve(io.BytesIO(b"Content-Length: no\r\n\r\n"), io.BytesIO())
        self.assertEqual(code, 0)

    def test_odd_headers_are_ignored(self):
        body_buf = io.BytesIO()
        _write_message(body_buf, {"jsonrpc": "2.0", "id": 1, "method": "shutdown"})
        payload = body_buf.getvalue()
        body = payload.split(b"\r\n\r\n", 1)[1]
        header = "X-Note: caf\u00e9\r\n".encode() + b"Not-A-Header\r\n"
        length = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        raw = header + length + body
        got = _read_message(io.BytesIO(raw))
        self.assertEqual(got["method"], "shutdown")
        self.assertEqual(got["id"], 1)

    def test_open_and_change_without_a_document(self):
        server = Server()
        self.assertIsNone(
            server.handle(
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {"textDocument": {"text": "!1.\n"}},
                }
            )
        )
        self.assertEqual(server.docs, {})
        uri = "file:///tmp/x.phyx"
        server.handle(_did_open(uri, "!1.\n"))
        server.handle(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didChange",
                "params": {
                    "textDocument": {"uri": uri},
                    "contentChanges": [{"range": {}}],
                },
            }
        )
        self.assertEqual(server.docs[uri], "!1.\n")
        server.handle(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didChange",
                "params": {"textDocument": {}, "contentChanges": [{"text": "!2.\n"}]},
            }
        )
        self.assertEqual(server.docs[uri], "!1.\n")

    def test_diagnostics_need_a_uri(self):
        code, replies, err, _out = _run_server(
            [
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {"textDocument": {"uri": "", "text": "!1.\n"}},
                },
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {"textDocument": {"uri": 1, "text": "!1.\n"}},
                },
                {"jsonrpc": "2.0", "method": "exit"},
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(_published(replies), [])

    def test_serve_reads_stdin(self):
        inp = io.BytesIO()
        _write_message(inp, {"jsonrpc": "2.0", "method": "exit"})
        inp.seek(0)
        out = io.BytesIO()

        class _In:
            buffer = inp

        class _Out:
            buffer = out

        with patch("phyx.lsp.sys.stdin", _In()), patch("phyx.lsp.sys.stdout", _Out()):
            code = serve()
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), b"")
