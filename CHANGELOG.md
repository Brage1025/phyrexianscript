# Changelog

All notable changes to this project are documented in this file.

The format is based on Keep a Changelog, and this project adheres to Semantic Versioning.

## Unreleased

## 1.7.10 - 2026-12-11

### Fixed

- `python -m phyx new NAME` now accepts only letters in NAME. A name with a digit or an underscore (`demo2`, `my_tool`) made a scaffold whose own test failed, because a φyrx word has no digits or underscores. The name `n` also failed, because the scaffold used `n` for the ability's object. It now uses `m` there.
- `python -m phyx fmt` now reads and writes a `.vphyx` file in its vertical layout. It used to fail with a confusing "quoted sentence never closes" fault.

## 1.7.9 - 2026-12-11

### Fixed

- φyrx now runs on platforms without threads, such as Pyodide, with the recursion ceiling lowered to 3000 there.

## 1.7.8 - 2026-12-11

### Added

- `python -m phyx --safe` refuses `brøtjt` and `mɴyrx`, and limits `bukð` to the shipped library and files inside the program's folder. It applies to a file, `-c`, the REPL, and `test`.

### Fixed

- `phyx fmt` treats a bare carriage return as a line break, so each sentence is formatted. Previously those sentences were joined onto the first line and the last line was copied again.

## 1.7.7 - 2026-12-10

### Fixed

- In the compiled engine, a baqilx now catches the too-deep fault, and the fault from an ability defined in an earlier sentence has no line and shows the ability stack, as the tree-walker does.
- Go to definition highlights the ability's name on the `ťe` line, including a name in a file cast with `bukð` and a name on an indented line.
- A fault inside an ability defined in another file or an earlier REPL sentence shows that text's line. A cast file is named. The calling text is not printed in its place.

## 1.7.6 - 2026-12-08

### Changed

- The compiled engine skips a parameter's operand check on code dominated by an earlier operation that has already accepted that parameter as a number. No program behaves differently.

### Fixed

- The compiled engine now evaluates an assert message only when the assertion fails and after the condition, as the tree-walker does.

## 1.7.5 - 2026-12-07

### Changed

- The PyPI project page now links to the changelog and the source repository.

### Fixed

- In a REPL session the compiled engine now shows the `in abilities:` chain for a fault inside an ability defined in an earlier sentence, as the tree-walker does.

## 1.7.4 - 2026-12-04

### Changed

- The compiled engine skips operand checks that cannot fail. No program behaves differently.

### Fixed

- A lint warning from the language server now underlines its line from the first non-whitespace character through the last. Hover and go-to-definition read the cursor as a UTF-16 column, and a column past the end of the line is clamped to that end.

## 1.7.3 - 2026-12-04

### Added

- The language server publishes parse errors and lint notes for an open φyrx document, and clears them when the document closes. The editor extension shows those diagnostics as squiggles and in the Problems panel. Diagnostics need phyx 1.7.3 or newer.

### Changed

- Editor extension 1.9.0 ships with this release.

## 1.7.2 - 2026-12-02

### Changed

- Editor extension 1.8.1 ships with this release. Its README now states the font licences correctly.
- The Ctrl-C and out-of-memory tests now also run on Windows.
- `phyx fetch` now downloads the fonts and the dictionary from pinned commits, checks their SHA-256 hashes, writes them atomically and reports a failed download as an error instead of a traceback; the fallback font links in rendered pages use the same pinned commit.

### Fixed

- The REPL now survives Ctrl-C at any point of a turn, including during `.load`.
- The fixed-seed parity test no longer fails on slow runners because its time budget is a runaway guard.
- `phyx lint` notes a short call of an ability brought in with `bukð`, including an ability cast through another file, with the same wording as a short call of an ability defined in the file. A `ťe` of the same name in the file still wins.
- In a persistent session, a nested ability that reads a name an enclosing ability bound as a plain local now sees that local when a later module sentence binds the same name, the same as the tree-walker.
- The compiled engine, in a persistent session, now faults when a nested ability assigns or loops over a name an enclosing ability fixed with `'u`, the same as the tree-walker. A read of that name still sees the constant.
- The compiled engine now agrees with the tree-walker on `'u` in a loop of a persistent session, in a qit handler after the baqilx body bound the name, and on the message for a second fix; the same programs now behave identically in both engines.
- The REPL Ctrl-C test no longer waits on a word that also appears in the banner, which made it fail on slow runners.
- The licence notes for the optional fonts, including the line printed by `phyx fetch`, now say that Phyrexian Regular is Wizards of the Coast's font used under the Fan Content Policy, not GPL-3.0.

## 1.7.1 - 2026-11-20

### Added

- The machine setting `phyx.pythonPath` chooses the Python interpreter or phyx executable that starts the language server. Leave it empty to search PATH.
- In an untrusted workspace the language server does not start. Syntax highlighting and the font commands still work, and the server starts when the workspace is trusted.
- The editor extension offers once to install the Phyrexian font the first time a φyrx file is open, when that font is not already installed for the user. `phyx.offerFontInstall` (default true) switches the offer off.

### Changed

- Editor extension 1.8.0 ships with this release.
- The editor extension turns off VS Code's non-ASCII and ambiguous-character highlighting for φyrx files only, so Restricted Mode does not box every character. Invisible characters are still flagged.
- The language server is started with `-P` and an absolute interpreter path. When it cannot start, one warning says that Python 3.11 or newer with phyx is required and can open `phyx.pythonPath`; a configured path is named in that warning. The font success message says to restart VS Code.
- **φyrx: Install fonts** no longer needs Python or `phyx`. It downloads Phyrexian Regular and Basilica from a pinned PhyrexianDictionary commit, checks each file's SHA-256, and installs them for the current user.
- The release checklist documents the Marketplace trusted-publishing policy.
- The editor README installs a local build from the `phyx-<version>.vsix` written by `npx --yes @vscode/vsce package --no-dependencies` in `editors/`, and its logo uses an absolute URL so the Marketplace and Open VSX pages can show it. `node editors/check.js` fails on a relative image address in that README.

### Fixed

- An installed phyx now keeps fetched fonts and the dictionary in a per-user data folder (`%LOCALAPPDATA%\phyx` on Windows, `~/Library/Application Support/phyx` on macOS, `$XDG_DATA_HOME/phyx` or `~/.local/share/phyx` elsewhere) instead of its install folder. `PHYX_ASSETS` still overrides, and source checkouts are unchanged.

## 1.7.0 - 2026-11-19

### Added

- CI's required status check is the `ci-passed` job. It fails unless `test`, `tree-walker`, `lint`, `fuzz`, `package`, and `extension` each finished as `success`. A skipped or cancelled job fails it. Publish workflows call CI before they upload. An extension publish step is skipped when that registry already has the `version` in `editors/package.json`, and the job fails if the registry query fails.
- The editor extension adds **φyrx: Install fonts**, which runs `phyx fetch` in an integrated terminal using the same Python command as `python -m phyx lsp`. Fonts are fetched into `assets/fonts` and are not bundled with the extension. **φyrx: Toggle Phyrexian font** sets the language-scoped `[phyx]` `editor.fontFamily` to Phyrexian followed by the current font, or clears it. The font is proportional, so it stays off until that command is run.
- `node editors/check.js` fails when a command declared in `editors/package.json` is not registered in `editors/extension.js`, when a `.ttf`, `.otf`, `.woff`, or `.woff2` file is under `editors/`, or when `editors/.vscodeignore` does not exclude `assets/` or `check.js`.
- The specification now defines every standard verb (arity, result, and faults) in section 5. `tests/test_spec_verbs.py` checks that each lexicon verb has a row and runs an example of each row on both engines.
- `docs/releasing.md` is the release checklist: which files hold a version, how to rename Unreleased, and what the two publish workflows run.
- `tests/test_versions.py` checks the version rule. `phyx.__version__` must match `pyproject.toml`, the spec heading must be the language major.minor, `## Unreleased` must be first, the next version heading must be the package version, and `editors/package.json` must be an `X.Y.Z` of its own.
- CI runs the suite on Ubuntu, Windows, and macOS, and adds the tree-walker, `ruff check .`, a 3000-program fuzz, coverage on Ubuntu 3.13 with no threshold, and a wheel and sdist install outside the checkout.
- A program runs on a thread with a 64 MiB stack. `PHYX_RECURSION` (decimal, default `16384`) is the host recursion ceiling, enough for a compiled ability about 8000 calls deep and capped at what that stack can hold. Deeper recursion is still `the abilities called each other too deeply`.

### Changed

- Section 9 of the specification now states when a change is a patch and when it is a minor version.
- The code base is formatted with ruff format, and CI checks it with `ruff format --check .`.
- CI runs on every pull request and on pushes to `main` only. The extension job runs `node editors/check.js`. Dependabot groups GitHub Actions updates into one weekly pull request.
- The root README Fan content section and the editor README replace the older Wizards wording with the Fan Content Policy disclaimer.
- Behaviour change: a number and a truth are different book keys. `1` and `əxbytp` are two entries in `tekt`, `tapq`, `ţə''`, `čxət'` and `dl`, and `samk` counts both. `0` and `bytp` are different keys as well. `rukxtekt` returns each key with the kind it was written with, in the order it was first written.
- Behaviour change: the message of `ɬšeɴazv` is the spoken form of the object, the same text `xušv` gives. Text is unchanged, a number is hexadecimal (`0a` stays `0a`), a list is φyrx list form, and a truth is its word. A caught `dekp` is still the object.
- `phyx.__version__` is the installed distribution's version (`importlib.metadata`). When the package is not installed, it is the `version` in `pyproject.toml` (`tomllib`). When neither can be read, it is `0+unknown`. An editable install keeps the previous metadata until `python -m pip install -e ".[dev]"` is run again.
- The specification heading names the language version (1.7), the first two numbers of the toolchain version.
- The Development Status classifier is Beta. The license field is the SPDX expression `MIT` and `license-files` lists `LICENSE`. The build requires setuptools >= 77.0.0. The OSI license classifier is removed. `include-package-data` is off, so the `phyx.lib` directory stays package data (`lib/*.phyx`) and setuptools no longer warns that `phyx.lib` is absent from `packages`.
- Behaviour change: `'iţpənn` outside an ability, and `lups` or `ɢnagɮ` outside a loop, are grammar faults with a line and a hint. The parser raises them, so neither engine can reach them at run time. A loop that only calls an ability does not make `lups` or `ɢnagɮ` in that ability legal. A legal use still passes through `baqilx`.
- Behaviour change: the tree-walker reports `the abilities called each other too deeply` with no line, the same as the compiled engine. The `in abilities:` stack stays.
- The compiled engine no longer treats a `'u` name as a local for the whole ability. A read before that `'u` sees the outer binding, or is an unknown word when there is none; the `'u` then fixes a local.
- The ability-stack line of a fault collapses consecutive repeats (`cnt x1000`). The first and last abilities stay visible.
- `tøwp` on text or a list, and `ronɣ`, stop at `100000` items (1,048,576). A longer result is a runtime fault, including `!"x"-100000000000-tøwp-samk`. An empty value repeated any number of times, and a negative count, stay empty.
- Behaviour change: a `qit` handler runs in the enclosing scope, the same scope as the tried body. `dekp` is assigned there and stays bound after the handler, and a name or ability bound in the handler stays bound.
- `'u` in an ability fixes a name of that ability and may shadow an outer name. A later plain assignment of that local constant is a fault (`was fixed in the past ('u) and cannot change`).
- A read of a name that is not bound yet is an unknown word, with the usual hint and line. That includes a read before a later assignment, a read after an untaken `ba`, a read after an empty `aχəw'`, and a sentence that is only a name or a literal. A compiled block that would otherwise be empty is `pass`.
- An ability rebinds a module name, a name of an enclosing ability, a loop item, or a question target when that binding already exists, and otherwise creates a local. An ability defined in the handler rebinds `dekp`. The compiled engine decides this when the assignment runs, so a name assigned later in the file, inside `ba` / `baxuφ` / `aχəw'`, or by an earlier persistent sentence, matches the tree-walker.
- Operands are evaluated left to right. When a later operand needs statements, each earlier operand that is not a literal is copied into a temporary first. `y-bump-babg` reads `y` before `bump` runs, in an ability and at module level.

### Fixed

- `phyx fetch` no longer fails when the font is already installed.
- Ctrl-C stops a running program again. The process prints `ɬšeɴazv: stopped` and exits `130`. In the REPL the same interrupt ends the sentence and returns to the prompt.
- A host `MemoryError` is the runtime fault `the program ran out of memory`. `baqilx` / `qit` can catch it.
- Source nested too deeply to lex, parse, compile, format, or lint is the grammar fault `this program is nested too deeply`, on the line where the nesting starts. Showing or comparing a value nested too deeply is the runtime fault `this value is nested too deeply`.
- `python -m phyx bench` always measures the compiled engine, including when `PHYX_TREEWALK=1`.
- Pure abilities no longer compile arithmetic to raw Python operators. Divide by zero, a bad kind, a negative `lu'f`, and adding a truth are `RuntimeFault`s with the tree-walker's message and hint, so `baqilx` can catch them. `əx` uses `truthy()`. The type test is skipped only when both objects are provably numbers.
- A negative number literal is parenthesised in the generated Python, so `əx2-2-lu'f` is 4 (`(-2) ** 2`), not `-(2 ** 2)`.

## 1.6.4

Extension icon. The language is still **1.6**.

- `brage1025.phyx` has a hex badge: `phyx-original` (white / gray-white split), `phyx-plain` (solid white hex, oil ϕ), `phyx-line` (white hex ring + ϕ). Closed **ϕ**, not the Wizards mana SVG.

## 1.6.3

Toolchain DX. The language is still **1.6**. `pip install phyx` and `brage1025.phyx` are 1.6.3.

- `phyx new NAME` writes a shebang program and a sibling `test_NAME.phyx`.
- `phyx lsp` is a stdlib JSON-RPC language server: complete markers/verbs/constants/`ťe` names, jump to `ťe`, hover. The editor extension starts it when `phyx` is on PATH.
- No extra book/text herds: the dictionary already names those operations as verbs.
- The same 1.6.3 VSIX is on [Open VSX](https://open-vsx.org/extension/brage1025/phyx) so Cursor’s in-editor marketplace can find it.

## 1.6.2

Marketplace listing text. The language and `pip install phyx` stay **1.6.1**.

- `brage1025.phyx` 1.6.2: the VSIX README names the live Marketplace listing instead of saying it is not on a marketplace.

## 1.6.1

The four consistency gaps, plus the shipping surface: git, CI, PyPI layout, and a Cursor / VS Code extension.

- `tests/phyx/` covers abilities, loops, list counts, and `ǩaπa`. A sibling `test_*.expected` file is exact UTF-8 stdout; without one, a file still passes when it finishes without a fault.
- `brøtjt` searches like a read: file directory, working directory, `PHYX_PATH`. It does not search `phyx/lib/` (herds are programs). `mɴyrx` writes next to the program and never searches, so a short name cannot clobber the library.
- `python -m phyx lookup` searches `phyx/vocabulary.py` (and conjugations). The fetched dictionary is extra when present.
- `editors/package.json` is a Cursor / VS Code extension (`brage1025.phyx`) on the Visual Studio Marketplace.
- GitHub Actions run `python -m unittest discover -s tests -v` and `python -m phyx test`. `pip install phyx` is on PyPI (1.6.1).

## 1.6.0

Phyrexian person inflection and Basilica numerals — still the dictionary, not English tense.

- Verbs accept tutorial chapter 3 conjugation (vowel before the last consonant; 1 me / 2 you / 3 they / 4 one). The lemma is 3→3. `babeg` is `babg`. Tense stays on `xe` / `'u` / `ba`. `python -m phyx explain babeg` names the persons.
- The lexer reads Basilica Mathematical Monospace hex digits as the same numerals as `0–9a–f`. ASCII `a` is still a name.

## 1.5.0

A complete language: shipped standard library, tests written in φyrx, editor grammars, and docs that start from zero.

- `bukð` searches the file's directory, the working directory, `PHYX_PATH`, then `phyx/lib/`. A name without a suffix is tried as `.phyx` then `.vphyx`.
- Shipped herds: `asərθ.phyx` (abs, gcd, min, max, sum), `ťewn.phyx` (map, filter, reverse, sort), `compleat.phyx` (both). `examples/lib_*` remain aliases.
- `python -m phyx test` runs `test_*.phyx`; `ǩaπa` is the assertion. `python -m phyx lib` lists the herds.
- TextMate and Vim grammars in `editors/`, generated from the lexicon.
- Docs: [docs/index.md](docs/index.md), [docs/tour.md](docs/tour.md), [docs/stdlib.md](docs/stdlib.md). Language tests live in `tests/phyx/`.

## 1.4.1

Bugs and documentation that had drifted from the language.

- Pure abilities no longer use Python `==` / `<` / `>`: `1-əxbytp-ǆ'ynpp` is false, and a number cannot be ordered against a truth. `bench` is a small factor over CPython, not 1.000×, because those checks remain.
- `lint` no longer flags `fn` (a stored ability) as English. Only statement keywords (`if`, `return`, …) are notes.
- A `xe` / `lo` sentence that opens a body (`:`) names `ťe` and `--ascii` (`Te` for `ťe`).
- Windows consoles: stdout/stderr prefer UTF-8 and will not crash on Phyrexian letters.
- Docs: `əx` as marker vs verb; `xə` / `ʁšθakɴ` evaluate every object; kinds of `ǆ'ynpp`; `--ascii` on lint/check; troubleshooting in the guide. Tests fail if a verb or CLI command disappears from the docs.

## 1.4.0

The language is the same Phyrexian. The toolchain now treats faults, explanation, and compiled shape as part of being a language.

- Faults carry a **hint** (what to do next) and an **ability stack** when they arise inside `ťe`.
- English mood words (`if`, `while`, `def`, …) in marker position are a grammar fault that names the Phyrexian marker.
- Unknown names suggest a nearby lexicon word or the English → Phyrexian mapping.
- `python -m phyx explain WORD` — markers, verbs, constants, punctuation, English aliases (`explain if` → `ba`).
- `python -m phyx fmt FILE` — canonical `-` separators and 4-space indent; notes and shebang kept. `--in-place` / `-o`.
- `python -m phyx lint FILE` — dropped `'iţpənn`, unused objects, English names used as names.
- Compiler emits nested Python expressions: `return fib(n-1)+fib(n-2)`, `while i < n:` (no ANF temps, no `while True`/`break` on a pure condition). After compile, `phyx bench` is ~1× CPython on recursive `fib`.
- REPL `.explain`.
- Spec: [docs/spec.md](docs/spec.md). Decisions: [docs/rationale.md](docs/rationale.md).

## 1.3.0

Turing-complete on CPython. Pure abilities compile to raw integer operators. `brøtjt` / `mɴyrx` for UTF-8 notes. Herds `min` / `max` / `sum` / `sort` / `reverse`. `phyx bench`, `phyx dis`. Docs for someone arriving from Python.

## 1.2.0

Named φyrx / PhyrxScript / PhyrexianScript. Modules (`bukð`), `'uxq`, `naķm`, shebang, official Phyrexian font family name.

## 1.1.0

Vertical script, ASCII transliteration, REPL, first-class abilities, lists and books.
