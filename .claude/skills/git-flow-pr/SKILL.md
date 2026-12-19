---
name: git-flow-pr
description: Start a change in HoxCore on the right branch, verify it, commit it with the project's conventions and open a pull request into develop. Use for any code, test or docs change; never push to master or develop.
---

# Git flow and pull requests for HoxCore

HoxCore's CI publishes packages from `develop` (TestPyPI) and `master` (PyPI,
plus a version bump, tag and GitHub Release). A stray push to either branch can
publish a build, so every change goes through a PR into `develop`.

## Hard rules

- Never push, force-push or merge into `master` or `develop`.
- Never open a PR into `master`; releases are done by the maintainer.
- Never edit version numbers (`pyproject.toml`, `src/hxc/__init__.py`,
  `docs/js/version.js`); the release workflow owns them.
- Never add `[skip ci]` to a commit message.
- Don't change `.github/workflows/` unless the task is about CI.

## 1. Start a branch from develop

```bash
git fetch origin
git checkout -b feature/<short-name> origin/develop   # new work
# or
git checkout -b fix/<short-name> origin/develop       # bug fix
```

Use short, lowercase, hyphenated names. An issue or ticket key may lead the
name (`feature/S4-03-snapshot-index`).

## 2. Make the change

Follow the architecture rules in `AGENTS.md`: logic in
`src/hxc/core/operations/`, thin CLI and MCP adapters, tests next to the code
you change. For specific kinds of change, also use the `add-cli-command`,
`add-mcp-tool` or `change-entity-field` skills.

## 3. Verify

```bash
pip install -e ".[dev]"                 # once per environment
black <changed .py files>
isort <changed .py files>
pytest                                  # full suite, must pass
```

Format only the files you changed; the existing tree is not fully
`black`/`isort`/`flake8`/`mypy` clean and unrelated reformatting makes review
harder. If you touched cross-platform code (paths, line endings, file
permissions), say in the PR that CI on Windows and macOS only runs after merge
into `develop`, so reviewers can check it.

## 4. Commit

Use Conventional Commits, as in the recent history:

```
feat: expose deterministic bounded full-snapshot indexing
fix: accept native Windows line endings in snapshot indexing
test: verify snapshot parser complexity and file-count limits
docs: <what changed>
chore: <tooling or housekeeping>
```

Keep the subject imperative and under about 72 characters. Split unrelated
changes into separate commits (for example `feat:` then `test:`).

## 5. Push the branch and open the PR into develop

```bash
git push -u origin <your-branch>
```

The repository's default branch is `master`, so set the base explicitly to
`develop` when opening the PR (for example
`gh pr create --base develop`, or `base=develop` in the API). In the
description, say what changed for a user of `hxc`, how you tested it, and
anything you could not verify.

## 6. After the PR

- Address review comments with new commits on the same branch; don't rewrite
  history once others have reviewed.
- If `develop` moved on, update your branch from `origin/develop` and re-run
  `pytest`.
- Leave merging to the maintainer.
