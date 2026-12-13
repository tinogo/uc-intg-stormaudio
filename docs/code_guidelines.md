# Code Style

- Use double quotes as default (don't mix and match for simple quoting).
- Add type hints to function parameters and return values (enforced by Ruff's `ANN` rules). Use `X | None` for values that may be missing and handle the `None` case explicitly instead of relying on exceptions.
- Validate optional command parameters (e.g. `params.get(...)`) before using them and return `StatusCodes.BAD_REQUEST` if a required value is missing.

## Tooling

The repository uses Ruff to lint and format the code and [ty](https://docs.astral.sh/ty/) for static type checking.
Both get installed automatically via:

```shell
uv sync --locked
```

### Verify

The following tests are run as GitHub Action for pull requests.
They can also be run anytime on a local developer machine:

```shell
uv run ruff check
uv run ruff format --check
uv run ty check
uv run pytest --cov
```

The linters and type checker also run as pre-commit hooks. Unit tests live in `tests/`.

### Mutation Testing

[mutmut](https://github.com/boxed/mutmut) checks how well the tests catch bugs. It changes the code in small ways
(e.g. `<` to `<=`) and runs the tests for each change. A *surviving* mutant is a change no test noticed. Log calls
(`_LOG.*(...)`) are not mutated (`do_not_mutate_patterns` in `pyproject.toml`), as their messages are not tested.

```shell
uv run mutmut run      # mutate the modules listed under [tool.mutmut] in pyproject.toml
uv run mutmut results  # list the surviving mutants
uv run mutmut browse   # inspect them interactively
```

The "Mutation testing" GitHub workflow runs it for every pull request and push to `main`, and on demand. It
reports the results in the job summary and fails if any mutant survives or has no tests; timeouts count as caught. If a
mutant can't be caught because it behaves exactly like the original code, simplify the code or exclude it with a
`# pragma: no mutate` comment. The workflow caches the `mutants/` folder, so mutmut only re-tests
the mutants affected by a change. A change to a non-Python file (such as the dependencies), `tests/conftest.py` or
`tests/helpers.py` makes mutmut re-test all mutants (`on_dependency_change` and `cache_invalidation_files` in
`pyproject.toml`). `.archignore` keeps the mutated copies in `mutants/` out of the architecture tests.

Locally, mutmut reuses `mutants/` in the same way. It compares non-Python files with the commit of its last full run,
so an uncommitted change to one re-tests all mutants on every run until you commit it. Delete the folder to force a
full run.

### Format Code
```shell
uv run ruff format
```

### Type Checking

Fix reported type errors instead of suppressing them. If a third-party API is typed too broadly, narrow the type
in an overriding method or with `typing.cast`. Only use `# ty: ignore[<rule>]` as a last resort and add a short
comment explaining why.
