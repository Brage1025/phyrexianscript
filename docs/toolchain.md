# φyrx toolchain

The interpreter, REPL, and script tools for **φyrx** (PhyrxScript / PhyrexianScript). Language pages: [index.md](index.md). Editor extension: [../editors/README.md](../editors/README.md).

---

## Command line

After `pip install phyx` (or `pip install -e .` from this folder), `phyx`, `phyrx`, `phyrxscript`, and `phyrexianscript` are identical. Without install, use `python -m phyx`.

A path with no subcommand is a program. Remaining words after the file are bound to `'uxq`.

```
python -m phyx                              REPL
python -m phyx FILE [ARG…]                  run
python -m phyx --ascii FILE [ARG…]          run with ASCII spelling
python -m phyx --safe FILE [ARG…]           run, refusing file reads, writes, and outside includes
python -m phyx --safe -c CODE [ARG…]        the same, for a string of sentences
python -m phyx --safe                       REPL in safe mode
python -m phyx -c CODE [ARG…]               run a string of sentences (subcommand: eval)
python -m phyx repl [--ascii]
python -m phyx run FILE [ARG…]              [--ascii] [--vertical | --horizontal]
python -m phyx check FILE [--ascii]
python -m phyx lint FILE [--ascii]
python -m phyx render FILE [-o out.html] [--title …] [--size 34]
python -m phyx transpose FILE [-o out] [--to-vertical | --to-horizontal] [--gap 1]
python -m phyx translit FILE [--reverse]
python -m phyx fetch
python -m phyx lookup WORD…
python -m phyx words
python -m phyx explain WORD…              English or Phyrexian
python -m phyx fmt FILE [-o out | -i]
python -m phyx bench [--size N] [--loops N]
python -m phyx dis FILE [--ascii]
python -m phyx test [PATH…] [--ascii] [--safe]
python -m phyx lib
python -m phyx new NAME [-d DIR] [--ascii]
python -m phyx lsp
python -m phyx -V
```

`python -m phyx --safe` runs a program with file access closed. `brøtjt` and `mɴyrx` raise a runtime fault (`brøtjt is not allowed in safe mode`, and the same shape for `mɴyrx`). `bukð` may cast the shipped library or a `.phyx` / `.vphyx` file whose resolved path stays inside the program's directory — the file's directory, or the working directory at the start of `-c` and the REPL. A path outside that directory, a `../` escape, and a symlink that points out are that fault. `PHYX_PATH` is not searched. The hint is `run without --safe if you trust this program`. An included file stays in safe mode with the same directory. `qab'`, `'uxq`, `pihš`, `krepg`, and `'ətsxn` are unchanged. `test` applies the flag to each program it runs. On `words`, `explain`, `lookup`, `fmt`, `lint`, `lib`, `new`, `lsp`, `bench`, `dis`, `fetch`, and `render` the flag is accepted and ignored. Safe mode does not limit CPU time or memory beyond the limits below, and it is not a sandbox. See [SECURITY.md](../SECURITY.md).

`explain` is the lexicon at the moment you need it: `explain if` names `ba`; `explain babg` is add. `fmt` rewrites `-` separators and 4-space indent; `^rukx` notes stay. On a `.vphyx` file it reads the vertical layout and writes it back vertical. `new NAME` writes `NAME.phyx` and `test_NAME.phyx`; NAME is letters only, because a φyrx word has no digits or underscores. `lint` names a dropped `'iţpənn`, an unused object, an English *keyword* used as a name (`if`, `return` — not `fn`, which is a normal binding), or an ability of arity 1 or more written with fewer objects than it wants (`!1-addtwo.` when `addtwo` wants two). That note names the ability, how many objects it wants, how many it got, and suggests `naķm` when the ability itself was the intended value (`addtwo-naķm`). Quoting with `naķm` stays silent, and so does handing the ability to `čtəčpliɣn` as its ability operand. The short form still runs. ASCII-capital files need `--ascii` on `run` / `check` / `lint` / `dis` / `test` (`examples/07_ascii.phyx`).

`test` runs `test_*.phyx` under the given paths (default `tests/`). A file passes when it finishes without a fault; `ǩaπa` (must) is the assertion. If a sibling `test_foo.expected` exists next to `test_foo.phyx`, stdout must match that UTF-8 text exactly. `lookup` searches the running lexicon (`phyx/vocabulary.py`); a fetched dictionary is extra. `lib` lists the shipped herds in `phyx/lib/`. `new NAME` writes `NAME.phyx` (shebang and a `ťe`) and `test_NAME.phyx`. `lsp` is the language server: complete the lexicon and `ťe` names, jump to the ability's name on its `ťe` line, hover, and publish diagnostics. On `textDocument/didOpen` and `textDocument/didChange` it parses and lints the full document and sends `textDocument/publishDiagnostics` (parse errors as errors, lint notes as warnings, source `phyx`). It does not run the program. `textDocument/didClose` publishes an empty list. Columns for diagnostics, hover, definition, and completion are UTF-16 code units. A lint warning underlines the line from the first non-whitespace character through the last. The editor shows squiggles and Problems entries with phyx 1.7.3 or newer. An older phyx sends no diagnostics, and the editor then shows no squiggles.

`bench` times compiled abilities after parse/compile, against the identical algorithms in Python. It always measures the compiled engine, including when `PHYX_TREEWALK=1` is set. `dis` prints the CPython a program compiles to. Pure abilities (no I/O) become ordinary `def` with nested integer expressions and `while cond:`. Equality and ordering keep Phyrexian kinds (`1` is not `əxbytp`). `PHYX_TREEWALK=1` restores the AST walker for every other command.

A program runs on a thread with a **64 MiB** stack. `PHYX_RECURSION` is the host recursion ceiling, a decimal integer. The default is `16384`, enough for a compiled ability about 8000 calls deep. A value above `16384` is refused: that is how many frames fit in the stack at 4 KiB each, so a deeper call is the fault `the abilities called each other too deeply` rather than a host crash. The tree-walker spends several host frames on each call, so the same ceiling is a shallower ability.

On platforms that cannot start threads, such as Pyodide, programs run on the host's own stack and the ceiling is lowered to 3000.

A runtime fault prints the source line, a caret, a **hint** (the next command or the Phyrexian word you wanted), and the **ability stack** when the fault sat inside `ťe`. The line comes from the text that defined the ability when that text is not the program being run: a file cast with `bukð` is named, and an earlier REPL sentence is shown without a file name. If that text is not known, no source line is printed. A run of the same ability is one entry with a count (`cnt x1000`). The first and last abilities in the stack stay visible.

`run` / implicit run pass `ARG…` to `'uxq`. `qab'` (kill) is the process exit code. A φyrx fault exits `1`. Ctrl-C while a program is running exits `130` and prints `ɬšeɴazv: stopped`. The program runs on a daemon thread, so that interrupt stops the thread and the process leaves. In the REPL the same interrupt ends the running sentence and returns to the prompt.

A first source line `#! /usr/bin/env phyx` is a shebang and is ignored.

---

## Interactive session

```
python -m phyx
```

```
φyrx (PhyrxScript / PhyrexianScript) — a programming language written in Phyrexian.
φyrx>
```

A sentence ending in `.` at column zero runs immediately. A body after `:` continues until a blank line. Abilities defined with `ťe` stay in the session.

| Command | Effect |
| --- | --- |
| `.help` | this language in brief |
| `.words` | markers, verbs, constants |
| `.explain WORD` | one marker, verb, or English word |
| `.names` | names currently bound |
| `.load PATH` | cast a `.phyx` file into the session |
| `.ascii` | toggle ASCII-capital spelling |
| `.quit` | leave |

`'uxq` is empty in the REPL. Use `.load` or `bukð` for files.

---

## Modules

`bukð` (play/cast) runs another file in the current session. Cycles are a grammar mistake.

Search order: the directory of the file that contains the `bukð` (the working directory in the REPL), the current working directory, each directory in `PHYX_PATH`, then the shipped library `phyx/lib/`. A name without a suffix is tried as `.phyx` then `.vphyx`.

`brøtjt` uses that order without `phyx/lib/` (notes are not herds). `mɴyrx` writes next to the file and does not search.

The including parser **sees** the included `ťe` names so you may write them as verbs. The included sentences **run** when `bukð` is evaluated, so the `bukð` sentence must appear *before* any sentence that calls those abilities or reads those bindings.

```
^lo-"compleat.phyx"-bukð.
!30-12-ǩeznasərθ.
```

`python -m phyx check FILE` parses (and follows `bukð` for names) but does not execute. `python -m phyx lib` lists the herds. Full ability list: [stdlib.md](stdlib.md).

Shipped libraries (`phyx/lib/`):

| File | Provides |
| --- | --- |
| `asərθ.phyx` | `abs`, `min`, `max`, `sum`, `ǩeznasərθ` (gcd) |
| `ťewn.phyx` | `map`, `filter`, `reverse`, `sort` |
| `compleat.phyx` | both of the above |

`examples/lib_asərθ.phyx` and `examples/lib_ťewn.phyx` are aliases of those herds.

---

## Vertical script

Phyrexian is read **top to bottom, columns left to right**. A `.phyx` file stores one Phyrexian line per text row (editors prefer that). A `.vphyx` file *is* the vertical layout.

```
python -m phyx transpose examples/01_welcome.phyx
python -m phyx examples/08_vertical.vphyx
python -m phyx render examples/09_sieve.phyx -o sieve.html
```

`render` writes a page in the official card font. The file is `Phyrexian-Regular.ttf`; its **family name is `Phyrexian`** (full name `Phyrexian Regular`). That is the name CSS and Windows use. `python -m phyx render` downloads and **embeds** a validated copy so the page cannot flash Latin fallbacks.

`python -m phyx fetch` also pulls **Basilica** (native hexadecimal glyphs). Basilica by GuruJ, CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/). On Windows it installs both fonts into the current user’s font folder so editors can select **Phyrexian**. The editor extension installs those same fonts on its own, from a pinned commit, and does not run `phyx fetch`. The lexer already reads those Mathematical Monospace digits as the same hex as `0–9a–f`. In a source checkout, fetched fonts and the dictionary live in `assets/` (gitignored). An installed phyx keeps them in a per-user data folder: `%LOCALAPPDATA%\phyx` on Windows, `~/Library/Application Support/phyx` on macOS, and `$XDG_DATA_HOME/phyx` or `~/.local/share/phyx` elsewhere. `PHYX_ASSETS` overrides that directory. When that per-user folder has no fonts yet, a valid font file still next to the installed package is read from there. A download is written to that per-user folder.

---

## Fonts and licences

Phyrexian Regular is Wizards of the Coast's font (© 2019 Wizards of the Coast, all rights reserved; made by Delve Fonts). It is not part of this project's licence and is not bundled. It is downloaded for the user and used under Wizards of the Coast's Fan Content Policy (https://company.wizards.com/en/legal/fancontentpolicy). Basilica by GuruJ, CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

The six fonts below are the faces in the PhyrexianDictionary repository. The licence column is what the font file itself states.

| Font | Maker | Licence stated in the file | Used | Why |
| --- | --- | --- | --- | --- |
| `Phyrexian-Regular.ttf` | Wizards of the Coast; manufactured by Delve Fonts LLC | None. Copyright © 2019 by Wizards of the Coast, a Hasbro Subsidiary. All rights reserved. | Yes | Card font (family name `Phyrexian`) for `render` and the editor. |
| `Basilica.otf` | GuruJ (2023) | CC-BY (https://creativecommons.org/licenses/by/4.0/). Derived from Progress Engine and remapped to the official Wizards transliteration. | Yes | Native hexadecimal glyphs. |
| `Phi_horizontal_gbrsh_9.8.ttf` | Phie (Stas.tk), 2022 | SIL Open Font License 1.1 | No | Missing glyphs for `! : ; ^ ' " ( ) * = < > ? @ #`. |
| `PhyrexianCompleat.ttf` | Osmago, built with FontStruct | "Open Font License", no version stated | No | No digits and little punctuation, and the licence names no version. |
| `Phyrexian_Engraved.otf` | Aldurethar | SIL Open Font License (OFL), no version stated | No | Lacks many lowercase letters, and the licence names no version. |
| `ProgressEngine.otf` | GuruJ, 2020 | None stated | No | No licence is stated. Basilica is derived from this face. |

Phi_horizontal, Phyrexian Compleat, Phyrexian Engraved and ProgressEngine are not offered because their glyph coverage or licence statement is not good enough for source code. Fonts are downloaded at a pinned commit with a SHA-256 check rather than bundled: the editor fetches Phyrexian Regular and Basilica from PhyrexianDictionary commit `f3ea2bd41c433976493862325d91435dc3522cc3` and checks each file's SHA-256. `python -m phyx fetch` downloads the fonts and the dictionary from pinned commits and checks each file's SHA-256. The dictionary is saved as `dictionary.json`. `python -m phyx lookup` searches that file when it is present.

---

## ASCII spelling

`--ascii` / `.ascii` / `translit`: an **upper-case** letter (or digraph) is the special letter it most resembles. Lower-case is untouched. Quoted text is untouched.

| Type | Meaning |
| --- | --- |
| `A O E` | `ɒ ø ə` |
| `S Z C J W` | `š ž č ǆ ẅ` |
| `TH DH NG NN LH LZ` | `θ ð ŋ ɴ ɬ ɮ` |
| `P PH T TT K KH GG GH` | `π φ ť ţ ǩ ķ ǧ ǥ` |
| `G X Q R` | `ɣ χ ɢ ʁ` |

So `TTE''` is `ţə''`, `aXEw'` is `aχəw'`, `PHyrx` is `φyrx`.

---

## Project layout

```
phyx/           lexer, parser, CPython compiler, evaluator, REPL, render
phyx/lib/       shipped herds (asərθ, ťewn, compleat)
docs/           index, tour, stdlib, guide, spec, reference, python, cookbook, toolchain, rationale
editors/        Cursor / VS Code extension (`package.json`) + Vim grammars
.github/        CI (`unittest` + `phyx test`) and PyPI publish on GitHub Release
examples/       programs, aliases of the herds, Turing machine, sort, file notes
tests/          python -m unittest discover -s tests -v
tests/phyx/     φyrx tests (`python -m phyx test`)
assets/         source checkout: font + dictionary after `phyx fetch` (gitignored)
```

---

## Embedding

```python
from phyx import parse, Interpreter, run_source

run_source('!"šdeχd".', argv=["ignored-by-this-program"])
```

`Interpreter(argv=[…], base_dir=…, ascii_mode=…, stdin=…, stdout=…)` is the evaluator. `parse` raises `PhyrexianError` subclasses (`LexError`, `ParseError`); running raises `RuntimeFault` / `UserMistake`. `format_error(err, source)` is the human-readable form with a caret. When the fault already carries the text of the ability that failed, that text is shown instead of `source`.

---

## CI and the index

GitHub Actions (`.github/workflows/ci.yml`) runs on pull requests and on pushes to `main` only. It runs `python -m unittest discover -s tests -v` and `python -m phyx test` on Ubuntu, Windows, and macOS for Python 3.11 and 3.13, and on Ubuntu for 3.12 and 3.14. Ubuntu 3.11 and 3.14 also run that suite with `PHYX_TREEWALK=1`. Ubuntu 3.13 writes a coverage report and does not set a minimum. Other jobs run `ruff check .`, `PHYX_FUZZ=3000` on `tests.test_parity_fuzz`, and `python -m build` / `twine check`, then install the wheel and the sdist outside the checkout. The extension job runs `node editors/check.js` and `node --test "editors/*.test.js"`. The last job is `ci-passed`. Ctrl-C is tested on Linux, macOS, and Windows. The out-of-memory fault is tested on Linux with `RLIMIT_AS` and on Windows with a Job Object process memory limit. It is still not tested on macOS, because macOS does not enforce `RLIMIT_AS`.

`pip install phyx` installs the latest release from the Python Package Index ([PyPI badge](https://img.shields.io/pypi/v/phyx), [project page](https://pypi.org/project/phyx/)). A GitHub Release retriggers `.github/workflows/publish.yml` (trusted publishing). `brage1025.phyx` is on the [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=brage1025.phyx) and [Open VSX](https://open-vsx.org/extension/brage1025/phyx) (Cursor’s in-editor marketplace). `.github/workflows/publish-extension.yml` packages `editors/` and publishes with `vsce publish --oidc` and `ovsx publish --trusted-publishing`. Both publish workflows run CI first. An extension publish step is skipped when the registry already has the same version. After Eclipse grants namespace ownership ([claim](https://github.com/EclipseFdn/open-vsx.org/issues/14213)), Open VSX Settings → Trusted Publishers: GitHub user `Brage1025`, repo `phyrexianscript`, workflow `publish-extension.yml`.

```
pip install phyx
```
