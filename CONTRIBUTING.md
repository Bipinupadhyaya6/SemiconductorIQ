# Contributing to SemiconductorIQ

## Team ownership

| Module | Primary owner |
|---|---|
| `backend/`, `agents/` | Dinesh |
| `data_engineering/` | Amit |
| `machine_learning/` | Bipin |
| `frontend/`, `infrastructure/` | Gourav |
| `docs/`, `tests/` | Shared; coordinate changes with module owners |

## Before you begin

1. Accept the GitHub collaboration invitation.
2. Clone the repository and configure your own Git author identity.
3. Confirm your assigned GitHub issue and its acceptance criteria.
4. Coordinate any changes to the shared data or API contracts.

## Development workflow

Start with a clean working tree. Create a new branch for each issue.

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/data-ingestion
```

Change the example branch name to match your task. Implement and run the relevant tests.

```bash
git status
git add data_engineering/
git diff --cached
git commit -m "feat(data): implement data ingestion"
git push -u origin feature/data-ingestion
```

Use your own module path. Do not commit unrelated work or secrets. For subsequent pushes on the same branch, use `git push`. When needed, update your branch using `git fetch origin` and `git merge origin/main` after saving or committing your local work.

## Commit conventions

- `feat`: a new feature
- `fix`: correction of a defect
- `docs`: documentation change
- `test`: tests
- `chore`: project configuration or maintenance
- `refactor`: structure improvement without intentional behavior change

## Pull requests

Open a PR with base `main` and compare your feature branch. Include:
- Related issue (for example, `Closes #3` only when that issue is actually completed).
- Summary of changes and affected modules.
- Test commands and actual results.
- Screenshots for UI changes, if useful.
- Known limitations and any changes to contracts.

Request at least one teammate's review. Address feedback and merge only when tests and acceptance criteria are satisfied. Do not push feature work directly to main. Delete the feature branch after merging.

## Data and security

Do not commit API keys, passwords, `.env`, local virtual environments, private manufacturing records or large generated artifacts. Use `.env.example` for variable names only. Attribute public datasets and respect their licenses. Keep model predictions and AI explanations transparent about uncertainty.

## Definition of done

- [ ] Assigned acceptance criteria are met.
- [ ] Code and relevant tests are present.
- [ ] Documentation and contracts are updated if necessary.
- [ ] No secrets or unrelated changes appear in the diff.
- [ ] Another team member has reviewed the changes.
- [ ] PR is merged and related issue is closed.
