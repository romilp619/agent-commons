# Contributing to Agent Commons

A useful first contribution is a small reproduction in a disposable Git repository. The CLI should remain usable on a laptop without provider credentials.

## Set up

From a clean checkout with Python 3.11+ and Git, run the standard-library suite.

```sh
python3 -m unittest discover -v
python3 -m agent_commons demo
python3 examples/council.py
```

To install the command for editing, use a virtual environment and `python -m pip install -e .`. For formatting, install `ruff==0.17.8` in that environment, then run `ruff check .` and `ruff format --check .`. Build with `python -m pip wheel . --no-deps -w dist`.

## Before opening a pull request

1. Check open issues or propose a small change with an observable outcome.
2. Add a failing test that captures the transition, error or output you intend to change.
3. Keep SQL parameterized and ownership transitions transactional. Do not execute stored text. Keep adapters pure and network access opt-in outside the core.
4. Update examples and document schema compatibility. Never commit a real board, private brief, token or test artifact containing user data.
5. Explain the behavior change and list the commands you actually ran. Mention any platform you could not test.

Use a branch and open a pull request against `main`. Contributions are licensed under the project's MIT license. Be constructive with newcomers and focus feedback on observable behavior. For security concerns, follow [SECURITY.md](SECURITY.md).
