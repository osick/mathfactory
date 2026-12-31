# Contributing

Reports and questions are as welcome as code. The most useful report comes from your own work: a step where the page did not say what to do next, or said something a mathematician would not understand.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Report a security problem [privately](SECURITY.md).

## Report something

Open an issue with what you did, what you expected, what happened, and the versions from **Help → About** or the output of `mathfactory doctor`. Leave out unpublished mathematics and the private link.

A question about statements, checks, statuses or agents' instructions probably belongs to [MathHarness](https://github.com/osick/mathharness/issues), which Math Factory shows.

## Before you write code

For anything larger than a small fix, open an issue first. Some things are decided, and it saves your time to know them:

- **MathHarness decides every status.** Math Factory shows it and never derives one of its own, least of all from a model's answer.
- **Nothing is ranked, scored or guessed** in the interface.
- **Nothing runs or is written** without a click on a dialog that shows it first. A commit or a signature is made only when you press the button for it, with what the dialog showed.
- **Plain words** that a mathematician uses. Technical records stay behind a closed line.
- **Nothing leaves the computer** by itself.
- **Few dependencies.** A new one needs a reason.

[AGENTS.md](AGENTS.md) holds all of these rules, for people and for agents. Larger decisions are in the [decision records](docs/adr/README.md).

## Work on the code

You need Python 3.11 or later, Git and Node.js 20 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
```

This runs the tests that need nothing else. [Setup](docs/dev/setup.md) explains the full suite with MathHarness, Firefox and the window, and [Development](docs/dev/README.md) lists the other pages.

Before you open a pull request:

```bash
ruff check src tests tools
ruff format --check src tests tools
mypy
python -m pytest -q
node --test tests/js/*.test.js desktop/test/*.test.js pi-math/test/*.test.js
```

CI runs the same, and the full suite with at least 80% coverage.

## A pull request

- One subject per pull request, from a branch off `main`.
- A fix comes with a test that fails without it.
- A change in behavior changes the page in [`docs/guide/`](docs/guide/README.md) that describes it, and adds a line to the [changelog](CHANGELOG.md).
- Say if an agent wrote the code. You are responsible for what you submit.
- Use an e-mail address in your commits that may be public; GitHub offers a no-reply one.

Your contribution is licensed under the [Apache License 2.0](LICENSE), as the project is.
