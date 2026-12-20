# SemiconductorIQ · Phase 12
## Automated API checks and contract delivery

The workflow runs on pull requests targeting main, pushes to main and manual dispatch. It uses a read-only repository token and requires no project secrets. After the tests pass, GitHub Actions generates an OpenAPI schema and uploads just `openapi.json` as the `secom-openapi` artifact for 14 days. The workflow does not publish a model, start a persistent service or deploy the project.

### Set up the branch

1. Finish the Phase 11 pull request. Check that its code and the Phase 8–10 modules are on main.
2. From the repository root in Git Bash, create the branch.

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/ml-ci
```

3. Extract this ZIP into `D:/SemiconductorIQ/`. Keep the `.github` directory at the repository root. Check that its workflow is present.
4. Use the working ML environment on your laptop.

```bash
source .venv/Scripts/activate
ls -a .github/workflows/
python -m unittest discover -s machine_learning/secom_api -t . -p 'test_*.py' -v
```

The expected total for Phases 8–12 is 15 tests. The service starts on a free local port and shuts down automatically. A server already on port 8001 can stay running.

### What runs

| Suite | Tests | Coverage |
|---|---:|---|
| Batch | 3 | Budget, ranking, overlap, tie handling and request validation |
| Monitoring | 5 | Missing rates, shifts, threshold boundaries, column order and score summaries |
| API integration | 7 | Service contract, export and reload, prediction, validation errors, queues, monitoring, missing reports and invalid explanation IDs |

The seven new tests build small synthetic datasets, fit temporary models and call the assembled FastAPI service over loopback. The tests redirect model and report paths to a temporary directory. They never need real sensor files, training artifacts, MLflow, or the original test period. They check software behavior. They cannot measure real failure detection performance.

Keep your existing ML environment for the real SECOM evaluation. The GitHub job uses an isolated Linux Python 3.12 environment with its own scientific package versions. Do not install `requirements-ci.txt` into the existing export environment. If you need to reproduce the runner on Windows and have Python 3.12, use an independent environment outside the repository.

```bash
py -3.12 -m venv "$HOME/secom-ci-312"
source "$HOME/secom-ci-312/Scripts/activate"
python -m pip install -r machine_learning/secom_api/requirements-ci.txt
python -m pip check
python -m unittest discover -s machine_learning/secom_api -t . -p 'test_*.py' -v
deactivate
```

### Open the pull request

```bash
git add .github/workflows/secom-api-ci.yml
git add machine_learning/secom_api/{CI.md,requirements-ci.txt,test_ci.py}
git diff --cached --name-only
```

Expect the four files above. Review the staged list before committing.

```bash
git commit -m "ci(ml): test SECOM API and publish OpenAPI contract"
git push -u origin feature/ml-ci
```

Open a pull request into main. A feature branch push alone does not trigger this workflow. Check **Actions → SECOM API CI → Test SECOM API**. A successful run should finish the tests and upload the artifact. After merging, check the main run too.

### Handoff

- Bipin checks the results and reproduces any failed test with the command above.
- Dinesh and Gourav can download `secom-openapi` from a successful run and use its schema to align the backend and dashboard. The schema describes the local ML app. Several response bodies still use generic dictionaries, so inspect the example payloads before connecting the shared frontend.
- Amit can keep sensor order and missing-value conventions aligned with the 590-value request schema.
- If GitHub reports no run, confirm the target branch, workflow location and repository Actions settings. If the workflow cannot be pushed, check the GitHub account's permission to update workflows. Keep private tokens out of commits and logs.
- A passing workflow supplies evidence for review. Enforcing a required check is a separate repository setting.
