# Roadmap

The language and toolchain versions are in the [README](../README.md#status) and [pyproject.toml](../pyproject.toml); the same file's classifiers name the supported Python versions. CI runs on Linux, macOS, and Windows ([.github/workflows/ci.yml](../.github/workflows/ci.yml)).

Nothing below is a promise, and nothing below adds a word or a form the Phyrexian dictionary does not have. Design constraints: [rationale.md](rationale.md).

## Already shipped

- Grammar: SOV postfix, hex numerals, mood markers, dictionary punctuation
- Chapter-3 verb person inflection; Basilica Mathematical Monospace numerals
- Turing-complete (`baxuφ`, unbounded lists, recursive `ťe`) — [examples/11_machine.phyx](../examples/11_machine.phyx)
- Compile to CPython (`PHYX_TREEWALK=1` is the tree-walker)
- Standard library `phyx/lib/` (`asərθ`, `ťewn`, `compleat`) and `bukð` search path
- `python -m phyx test` / `python -m phyx lib` / lexicon `lookup`
- `phyx new` and `phyx lsp`
- Docs: [tour](tour.md), [index](index.md), [stdlib](stdlib.md), [spec](spec.md), [guide](guide.md), [reference](reference.md)
- `fmt`, `lint`, `explain`, `dis`, `bench`, REPL, render, fetch
- TextMate and Vim grammars generated from the lexicon
- Git history on the public repository, CI, `pip install phyx`, the Visual Studio Marketplace listing, and Open VSX (`brage1025.phyx`)

## Known issues

- **Guarded arithmetic.** The compiled engine skips an operand check that cannot fail: an integer literal, a plain local whose every assignment in that ability is a number, and an ability parameter that an earlier operation has already accepted as a number. The parameter proof holds on code that operation dominates: later statements in the same block, nested blocks of those statements, both branches and the code after a `ba` whose condition established it, and the body and the code after a `baxuφ` or `aχəw'` whose condition or iterable established it. A parameter's first use on each path still has the check. So does a name that can hold more than one kind, a parameter the ability assigns (including a `?` target, an `aχəw'` item, or a `qit` name), a parameter a nested ability mentions, a read through `'u`, and every parameter in a persistent session. A fact learned inside one branch, a loop body, a `baqilx` body, or a handler does not hold outside that block. `python -m phyx bench` prints the ratio. On the defaults (`--size 16`, `--loops 20000`), five runs on this machine had a median ratio of 1.7× for fib (median times 0.31 ms and Python's 0.19 ms) and 1.8× for the loop (median times 1.46 ms and 0.80 ms). The ratio still varies by machine. Compiling an ordering of unlike kinds to raw Python `<` stays rejected: `1 == True` is not Phyrexian (1.4.1). Refs [#3](https://github.com/Brage1025/phyrexianscript/issues/3)
- **Ctrl-C and out-of-memory on CI.** Ctrl-C is tested on Linux, macOS, and Windows ([tests/test_host_faults.py](../tests/test_host_faults.py)). Windows starts the child in its own process group and sends `CTRL_BREAK_EVENT` (`SIGBREAK` raises `KeyboardInterrupt`); Linux and macOS send `SIGINT`. The out-of-memory fault is tested on Linux with `RLIMIT_AS` and on Windows with a Job Object process memory limit. It is still not tested on macOS, because macOS does not enforce `RLIMIT_AS` ([docs/toolchain.md](toolchain.md)).

## Planned work

Unscheduled. Taking an item up is a later decision.

- An optional `--safe` flag for running other people's programs. Today a program can read and write files, cast other files, and exit the process ([SECURITY.md](../SECURITY.md)).
- Fixes for the known issues above, if one of them is taken up. What remains of guarded arithmetic still has to keep Phyrexian kinds.

## Will not be added

Floats, classes, infix `+`, decimal literals, `async`, comprehensions, `json` / `re` as host builtins.

Extra book and text herds were not added. The dictionary already has `tekt` (book), `rukx` (note), `rukxtekt` (notebook), `tluxt` (copy), `ťewn` (list), and verbs for split, join, length, and slice. `min` / `sort` are herds because the dictionary has no such words.

If a change needs a word the dictionary does not have, the change is wrong, or the dictionary grew and the mapping can be revisited in the open. The record of that rule is [rationale.md](rationale.md).

## How language decisions are made

The language is the Phyrexian dictionary's grammar and lexicon. A proposal is judged against [rationale.md](rationale.md). Anything that needs a word or a form the dictionary lacks is out of scope. A behaviour change goes through [spec.md](spec.md), [reference.md](reference.md), and [CHANGELOG.md](../CHANGELOG.md) in one branch, with a parity test that runs both engines. The maintainer decides.
