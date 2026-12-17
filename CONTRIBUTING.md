# Contributing to gammalevels

Thanks for helping. Small fixes are as welcome as big features.

## Set up

```bash
git clone https://github.com/everrisellc2026-byte/gammalevels
cd gammalevels
pip install -e ".[dev,yahoo]"
pytest
```

## Pull requests

- One change per pull request, with a short description of what and why.
- Add or update a test in `tests/` for any change in behaviour.
- Keep the math explained: if you change a formula or assumption, update the "How it works" section of the README.
- `pytest` must pass.

## Good first issues

Look for the `good first issue` label: new data loaders, docs, examples and tests are great places to start.

## Reporting bugs

Open an issue with the command you ran, the input (a small CSV if possible), what you expected and what you got.
