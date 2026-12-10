"""Language server for φyrx: complete the lexicon, jump to ``ťe``, publish diagnostics.

JSON-RPC 2.0 over stdin/stdout with ``Content-Length`` headers.
No third-party packages.  ``python -m phyx lsp``.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from . import __version__, ast
from .errors import PhyrexianError
from .hints import explain_word
from .lexer import Token, is_letter, tokenize, transliterate
from .lint import lint_program
from .parser import parse
from .paths import resolve_cast
from .values import to_source
from .vocabulary import CAST_WORD, CONSTANTS, MARKERS, VERBS


def _uri_to_path(uri: str) -> Path | None:
    if not uri:
        return None
    parsed = urlparse(uri)
    if parsed.scheme and parsed.scheme != "file":
        return None
    path = url2pathname(unquote(parsed.path or uri))
    if parsed.netloc and sys.platform == "win32":
        path = f"//{parsed.netloc}{path}"
    return Path(path)


def _path_to_uri(path: Path) -> str:
    return path.resolve().as_uri()


def token_at(source: str, line: int, character: int, *, ascii_mode: bool = False) -> Token | None:
    """Token covering 0-based ``line`` / ``character``. ``None`` if the source will not lex."""
    try:
        toks = tokenize(source, ascii_mode=ascii_mode)
    except PhyrexianError:
        return None
    target_line = line + 1
    target_col = character + 1
    hit: Token | None = None
    for tok in toks:
        if tok.line != target_line or tok.kind == "EOF":
            continue
        text = tok.value if isinstance(tok.value, str) else (str(tok.value) if tok.value is not None else "")
        start = tok.col
        end = tok.col + max(len(text), 1)
        inside = start <= target_col < end
        at_word_end = tok.kind == "WORD" and target_col == end
        if not (inside or at_word_end):
            continue
        if tok.kind == "WORD":
            return tok
        hit = tok
    return hit


def _walk_stmts(stmts: list[ast.Stmt]):
    for stmt in stmts:
        yield stmt
        for attr in ("body", "orelse", "handler"):
            inner = getattr(stmt, attr, None)
            if inner:
                yield from _walk_stmts(inner)


def _include_paths(source: str, base_dir: Path | None, *, ascii_mode: bool) -> list[Path]:
    try:
        toks = tokenize(source, ascii_mode=ascii_mode)
    except PhyrexianError:
        return []
    found: list[Path] = []
    for i, tok in enumerate(toks):
        if tok.kind != "WORD" or tok.value != CAST_WORD:
            continue
        j = i - 1
        while j >= 0 and toks[j].kind == "SEP":
            j -= 1
        if j < 0 or toks[j].kind != "STRING":
            continue
        path = resolve_cast(str(toks[j].value), base_dir)
        if path is not None:
            found.append(path)
    return found


def _name_columns(source: str, *, ascii_mode: bool) -> dict[str, tuple[int, int]]:
    """Ability name → (1-based line, 0-based code-point column) of its name token.

    The column is on the line the lexer indexed. A name that is not a word on
    that ``ťe`` header is absent, and the caller keeps the old one-character span.
    """
    try:
        toks = tokenize(source, ascii_mode=ascii_mode)
    except PhyrexianError:
        return {}
    found: dict[str, tuple[int, int]] = {}
    for i, tok in enumerate(toks):
        if tok.kind != "START" or tok.value != "^":
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if nxt is None or nxt.kind != "WORD" or nxt.value != "ťe":
            continue
        words: list[Token] = []
        j = i + 2
        while j < len(toks) and toks[j].kind in ("WORD", "SEP"):
            if toks[j].kind == "WORD":
                words.append(toks[j])
            j += 1
        if not words:
            continue
        name = words[-1]
        found[str(name.value)] = (name.line, name.col - 1)
    return found


def abilities_in(
    source: str,
    *,
    base_dir: Path | str | None = None,
    ascii_mode: bool = False,
    origin: Path | None = None,
    seen: set[Path] | None = None,
) -> dict[str, tuple[Path | None, int, int | None]]:
    """``ťe`` names → (file or None for the buffer, 1-based line, name column).

    The column is a 0-based code-point index of the name token on that line,
    or ``None`` when the token cannot be found.
    """
    folder = Path(base_dir) if base_dir is not None else (origin.parent if origin else None)
    out: dict[str, tuple[Path | None, int, int | None]] = {}
    columns = _name_columns(source, ascii_mode=ascii_mode)
    try:
        program = parse(source, ascii_mode=ascii_mode, base_dir=folder)
    except PhyrexianError:
        program = []
    for stmt in _walk_stmts(program):
        if isinstance(stmt, ast.FuncDef):
            located = columns.get(stmt.name)
            column = located[1] if located is not None and located[0] == stmt.line else None
            out[stmt.name] = (origin, stmt.line, column)
    visited = seen if seen is not None else set()
    for path in _include_paths(source, folder, ascii_mode=ascii_mode):
        key = path.resolve()
        if key in visited:
            continue
        visited.add(key)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        nested = abilities_in(
            text,
            base_dir=path.parent,
            ascii_mode=ascii_mode,
            origin=path,
            seen=visited,
        )
        for name, loc in nested.items():
            out.setdefault(name, loc)
    return out


def completions_for(
    source: str,
    *,
    base_dir: Path | str | None = None,
    ascii_mode: bool = False,
    origin: Path | None = None,
) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()

    def add(label: str, kind: int, detail: str, doc: str = "") -> None:
        if label in seen:
            return
        seen.add(label)
        item = {"label": label, "kind": kind, "detail": detail}
        if doc:
            item["documentation"] = doc
        items.append(item)

    for w, (kind, gloss) in MARKERS.items():
        add(w, 14, f"mood / {kind}", gloss)
    for v in VERBS.values():
        add(v.word, 3, v.gloss, v.doc)
    for w, val in CONSTANTS.items():
        add(w, 21, "constant", to_source(val))
    for name, (_path, _line, _column) in abilities_in(source, base_dir=base_dir, ascii_mode=ascii_mode, origin=origin).items():
        add(name, 3, "ťe", "user ability")
    return items


def definition_at(
    source: str,
    line: int,
    character: int,
    *,
    base_dir: Path | str | None = None,
    ascii_mode: bool = False,
    origin: Path | None = None,
) -> tuple[Path | None, int, int | None] | None:
    """Location of the ``ťe`` the cursor is on, or ``None``.

    The tuple is the file (``None`` for this buffer), the 1-based line, and the
    0-based code-point column of the name token. The column is ``None`` when
    that token cannot be found. ``character`` is a UTF-16 code unit offset,
    clamped to the line.
    """
    character = _lookup_column(source, line, character, ascii_mode=ascii_mode)
    tok = token_at(source, line, character, ascii_mode=ascii_mode)
    if tok is None or tok.kind != "WORD":
        return None
    name = str(tok.value)
    abilities = abilities_in(source, base_dir=base_dir, ascii_mode=ascii_mode, origin=origin)
    return abilities.get(name)


def hover_at(
    source: str,
    line: int,
    character: int,
    *,
    ascii_mode: bool = False,
) -> str | None:
    """Text for the token at an LSP position, or ``None``.

    ``character`` is a UTF-16 code unit offset, clamped to the line.
    """
    character = _lookup_column(source, line, character, ascii_mode=ascii_mode)
    tok = token_at(source, line, character, ascii_mode=ascii_mode)
    if tok is None:
        return None
    if tok.kind == "WORD":
        return explain_word(str(tok.value))
    if tok.kind in ("START", "END", "COLON", "SEP", "COMMA") and isinstance(tok.value, str):
        return explain_word(tok.value)
    return None


def _prepared_text(source: str) -> str:
    """BOM stripped and a leading shebang blanked, before NFC."""
    text = source.lstrip("\ufeff")
    if text.startswith("#!"):
        nl = text.find("\n")
        text = "\n" if nl < 0 else "\n" + text[nl + 1 :]
    return text


def _line_at(text: str, line0: int) -> str:
    parts = text.split("\n")
    if line0 < 0 or line0 >= len(parts):
        return ""
    return parts[line0].rstrip("\r")


def _lexer_line(source: str, line0: int, *, ascii_mode: bool) -> str:
    """The line the lexer indexed, so a column is a code-point offset into it."""
    text = unicodedata.normalize("NFC", source.lstrip("\ufeff"))
    if text.startswith("#!"):
        nl = text.find("\n")
        text = "\n" if nl < 0 else "\n" + text[nl + 1 :]
    if ascii_mode:
        text = transliterate(text)
    return _line_at(text, line0)


def _document_line(source: str, line0: int) -> str:
    """The editor's line, before NFC. An LSP column counts UTF-16 units on it."""
    return _line_at(_prepared_text(source), line0)


def _code_point_column(line_text: str, utf16: int) -> int:
    """Code-point index of an LSP column, clamped to ``line_text``."""
    if utf16 <= 0:
        return 0
    units = 0
    for index, ch in enumerate(line_text):
        if units == utf16:
            return index
        width = 2 if ord(ch) > 0xFFFF else 1
        if units + width > utf16:
            return index
        units += width
    return len(line_text)


def _lookup_column(source: str, line0: int, utf16: int, *, ascii_mode: bool) -> int:
    """Code-point index the lexer uses for an LSP column.

    ASCII mode transliterates after NFC, so the column is read on that line,
    the same way a diagnostic column is. Otherwise the column is a UTF-16
    offset into the raw line, and the index is where that prefix lands once
    NFC has merged it. A column inside a sequence NFC merges is that merged
    character. A column past the end of the line is the end of the line.
    """
    if ascii_mode:
        return _code_point_column(_lexer_line(source, line0, ascii_mode=True), utf16)
    raw = _document_line(source, line0)
    raw_index = _code_point_column(raw, utf16)
    if raw_index >= len(raw):
        return len(unicodedata.normalize("NFC", raw))
    before = len(unicodedata.normalize("NFC", raw[:raw_index]))
    merged = len(unicodedata.normalize("NFC", raw[: raw_index + 1]))
    if before > 0 and merged == before:
        return before - 1
    return before


def _lint_code_span(source: str, line0: int, *, ascii_mode: bool) -> tuple[int, int]:
    """Code points from the first non-whitespace character through the last.

    A blank or whitespace-only line is the old one-character span, 0 to 1.
    """
    line_text = _lexer_line(source, line0, ascii_mode=ascii_mode)
    start = 0
    while start < len(line_text) and line_text[start].isspace():
        start += 1
    end = len(line_text)
    while end > start and line_text[end - 1].isspace():
        end -= 1
    if start >= end:
        return 0, 1
    return start, end


def _utf16_column(line_text: str, index: int) -> int:
    """LSP column for a code-point offset. A scalar above U+FFFF is two units."""
    if index <= 0:
        return 0
    head = line_text[:index]
    return len(head.encode("utf-16-le")) // 2 + (index - len(head))


def _name_range(source: str, line0: int, column: int | None, *, ascii_mode: bool) -> dict:
    """UTF-16 span of the name token. A missing token is the first code point."""
    if column is None:
        return _lsp_range(source, line0, 0, 1, ascii_mode=ascii_mode)
    line_text = _lexer_line(source, line0, ascii_mode=ascii_mode)
    if column < 0 or column >= len(line_text) or not is_letter(line_text[column]):
        return _lsp_range(source, line0, 0, 1, ascii_mode=ascii_mode)
    end = column + 1
    while end < len(line_text) and is_letter(line_text[end]):
        end += 1
    return _lsp_range(source, line0, column, end, ascii_mode=ascii_mode)


def _source_for_definition(buffer: str, dest: Path | None, here: Path | None) -> str:
    """Text of the file that holds the ``ťe``, preferring the open buffer."""
    if dest is None:
        return buffer
    if here is not None:
        try:
            if dest.resolve() == here.resolve():
                return buffer
        except OSError:
            return buffer
    try:
        return dest.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def _lsp_range(source: str, line0: int, start: int, end: int, *, ascii_mode: bool) -> dict:
    line_text = _lexer_line(source, line0, ascii_mode=ascii_mode)
    return {
        "start": {"line": line0, "character": _utf16_column(line_text, start)},
        "end": {"line": line0, "character": _utf16_column(line_text, end)},
    }


def _diagnostic(
    source: str,
    line0: int,
    start: int,
    end: int,
    severity: int,
    message: str,
    *,
    ascii_mode: bool,
    code: object = None,
) -> dict:
    item = {
        "range": _lsp_range(source, line0, start, end, ascii_mode=ascii_mode),
        "severity": severity,
        "source": "phyx",
        "message": message,
    }
    if code not in (None, ""):
        item["code"] = code
    return item


def diagnostics_for(
    source: str,
    *,
    base_dir: Path | str | None = None,
    ascii_mode: bool = False,
    follow_casts: bool = True,
) -> list[dict]:
    """Parse errors and lint notes for ``source``.

    This parses and lints. It does not compile or run the program.
    ``base_dir`` is the document's directory, used for ``bukð`` the same way
    ``phyx lint`` uses the file's directory. ``follow_casts`` false skips
    cast files, so a buffer with no file path is not linted against imports.
    """
    folder = Path(base_dir) if base_dir is not None else None
    try:
        brought: dict[str, int] = {}
        program = parse(
            source,
            ascii_mode=ascii_mode,
            base_dir=folder,
            imported=brought,
            follow_casts=follow_casts,
        )
    except PhyrexianError as err:
        line = max((err.line or 1) - 1, 0)
        col = max((err.col or 1) - 1, 0)
        msg = err.message
        if err.hint:
            msg = f"{msg} — {err.hint}"
        return [_diagnostic(source, line, col, col + 1, 1, msg, ascii_mode=ascii_mode)]
    out: list[dict] = []
    for note in lint_program(program, imported=brought):
        line = max((note.line or 1) - 1, 0)
        start, end = _lint_code_span(source, line, ascii_mode=ascii_mode)
        out.append(
            _diagnostic(
                source,
                line,
                start,
                end,
                2,
                note.message,
                ascii_mode=ascii_mode,
                code=getattr(note, "code", None),
            )
        )
    return out


def _read_message(inp) -> dict | None:
    headers: dict[str, str] = {}
    while True:
        line = inp.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        try:
            text = line.decode("ascii")
        except UnicodeDecodeError:
            continue
        if ":" in text:
            key, value = text.split(":", 1)
            headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = inp.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _write_message(out, payload: dict) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    out.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii"))
    out.write(raw)
    out.flush()


class Server:
    def __init__(self) -> None:
        self.docs: dict[str, str] = {}

    def _doc(self, uri: str) -> tuple[str, Path | None]:
        text = self.docs.get(uri, "")
        path = _uri_to_path(uri)
        return text, path

    def handle(self, msg: dict) -> dict | None:
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params") or {}
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "capabilities": {
                        "textDocumentSync": 1,
                        "completionProvider": {"triggerCharacters": ["-"]},
                        "definitionProvider": True,
                        "hoverProvider": True,
                    },
                    "serverInfo": {"name": "phyx", "version": __version__},
                },
            }
        if method == "shutdown":
            return {"jsonrpc": "2.0", "id": req_id, "result": None}
        if method in ("initialized", "exit", "textDocument/didClose"):
            return None
        if method == "textDocument/didOpen":
            doc = params.get("textDocument") or {}
            uri = doc.get("uri")
            if uri:
                self.docs[uri] = doc.get("text") or ""
            return None
        if method == "textDocument/didChange":
            doc = params.get("textDocument") or {}
            uri = doc.get("uri")
            changes = params.get("contentChanges") or []
            if uri and changes:
                last = changes[-1]
                if "text" in last:
                    self.docs[uri] = last["text"]
            return None
        if method == "textDocument/completion":
            uri = (params.get("textDocument") or {}).get("uri", "")
            pos = params.get("position") or {}
            text, path = self._doc(uri)
            # The list is the whole lexicon. The cursor column is not used,
            # and items carry no text edit.
            _ = pos
            items = completions_for(
                text,
                base_dir=path.parent if path else None,
                origin=path,
            )
            return {"jsonrpc": "2.0", "id": req_id, "result": items}
        if method == "textDocument/definition":
            uri = (params.get("textDocument") or {}).get("uri", "")
            pos = params.get("position") or {}
            text, path = self._doc(uri)
            loc = definition_at(
                text,
                int(pos.get("line", 0)),
                int(pos.get("character", 0)),
                base_dir=path.parent if path else None,
                origin=path,
            )
            if loc is None:
                return {"jsonrpc": "2.0", "id": req_id, "result": None}
            dest, line, column = loc
            target = dest if dest is not None else path
            if target is None:
                target_uri = uri
            else:
                target_uri = _path_to_uri(target)
            line0 = max(line - 1, 0)
            # The span is the name token on the ťe line, in UTF-16. The text is
            # the file that holds the definition, and a missing token stays the
            # first code point of that line.
            def_source = _source_for_definition(text, dest, path)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "uri": target_uri,
                    "range": _name_range(def_source, line0, column, ascii_mode=False),
                },
            }
        if method == "textDocument/hover":
            uri = (params.get("textDocument") or {}).get("uri", "")
            pos = params.get("position") or {}
            text, _path = self._doc(uri)
            shown = hover_at(
                text,
                int(pos.get("line", 0)),
                int(pos.get("character", 0)),
            )
            if not shown:
                return {"jsonrpc": "2.0", "id": req_id, "result": None}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": {"kind": "plaintext", "value": shown}},
            }
        if req_id is not None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"method not found: {method}"},
            }
        return None

    def serve(self, inp=None, out=None) -> int:
        inp = inp if inp is not None else sys.stdin.buffer
        out = out if out is not None else sys.stdout.buffer
        while True:
            try:
                msg = _read_message(inp)
            except (OSError, json.JSONDecodeError, ValueError):
                break
            if msg is None:
                break
            if msg.get("method") == "exit":
                return 0
            reply = self.handle(msg)
            if reply is not None:
                _write_message(out, reply)
            for note in self._diagnostics_notifications(msg):
                _write_message(out, note)
            if msg.get("method") == "shutdown":
                continue
        return 0

    def _diagnostics_notifications(self, msg: dict) -> list[dict]:
        method = msg.get("method")
        if method not in ("textDocument/didOpen", "textDocument/didChange", "textDocument/didClose"):
            return []
        params = msg.get("params") or {}
        uri = (params.get("textDocument") or {}).get("uri")
        if not isinstance(uri, str) or not uri:
            return []
        if method == "textDocument/didClose":
            diagnostics: list[dict] = []
        else:
            diagnostics = self._diagnostics(uri)
        return [
            {
                "jsonrpc": "2.0",
                "method": "textDocument/publishDiagnostics",
                "params": {"uri": uri, "diagnostics": diagnostics},
            }
        ]

    def _diagnostics(self, uri: str) -> list[dict]:
        text, path = self._doc(uri)
        # A file:// URI resolves casts next to that file. untitled: and any
        # other scheme have no file, so cast files are not read.
        folder = path.parent if path is not None else None
        try:
            return diagnostics_for(text, base_dir=folder, follow_casts=path is not None)
        except Exception as err:
            detail = " ".join(str(err).split()) or type(err).__name__
            sys.stderr.write(f"phyx lsp: diagnostics failed: {detail}\n")
            sys.stderr.flush()
            return []


def serve() -> int:
    return Server().serve()
