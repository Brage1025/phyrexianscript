## Summary

## Related issue

Refs #

`Fixes #` closes the issue on merge.

## Checklist

- [ ] `python -m unittest discover -s tests -v`
- [ ] `python -m phyx test`
- [ ] `ruff check .`
- [ ] `ruff format --check .`
- [ ] `python -m mypy`
- [ ] `PHYX_TREEWALK=1 python -m unittest discover -s tests -v`
- [ ] `PHYX_TREEWALK=1 python -m phyx test`
- [ ] Pull requests that touch `editors/`: `node editors/check.js` and `node --test "editors/*.test.js"`
- [ ] A semantic change has a parity test in [`tests/test_engine_parity.py`](https://github.com/Brage1025/phyrexianscript/blob/main/tests/test_engine_parity.py). The compiled engine and the tree-walker agree.
- [ ] A user-visible change has an entry under `## Unreleased` in `CHANGELOG.md`
- [ ] Documentation is updated where behaviour changed
- [ ] No version number is changed (only release pull requests do that)

On PowerShell, set `$env:PHYX_TREEWALK = "1"` for the two tree-walker commands.
