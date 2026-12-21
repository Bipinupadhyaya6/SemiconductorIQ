# Phase 31A release checks

This overlay adds a separate read-only GitHub Actions workflow. Keep the existing SECOM API CI workflow for OpenAPI publication. The new job runs on pull requests to main, pushes to main or feature/phase31-ci, or manual dispatch. It has no deployment credentials or production data. It runs frontend syntax and unit tests, the ML API suite, backend tests, packaging tests, and a synthetic restore exercise. The restore test uses minimal tables and confirms that existing sessions do not transfer.

## Run locally

Use a clean checkout with Node 22 and a disposable Python 3.12 environment. Keep production model dependencies in their existing environment.

```bash
python -m pip install -r machine_learning/secom_api/requirements-ci.txt 'httpx>=0.27,<0.29'
python -m pip check
python tools/phase31/verify.py
```

## Inspect the server

Run the following from Windows Git Bash in the checkout after reviewing inspect.sh. Substitute the Azure public IP for VM_IP. The script checks service status, working directory, tracked changes, expected file locations, Python version and free disk space. It assumes the Phase 28 default locations. It reads no database records or credentials.

```bash
tr -d '\r' < tools/phase31/inspect.sh | ssh -i ~/.ssh/semiconductoriq azureuser@VM_IP 'bash -s'
```

## Deployment follow-up

Confirm that main includes the online entry point and the service can be reproduced. Reconcile any VM-only edits and preserve the original training metadata separately from the VM runtime. Keep datasets, models, reports, secrets, the virtual environment and live databases outside automated code replacements. Before deploying, verify a fresh snapshot, test a staged candidate, then switch code and check HTTPS health. Keep the previous release for rollback. Database migrations require a separate recovery plan. This workflow does not deploy, restart services, or change branch protection.
