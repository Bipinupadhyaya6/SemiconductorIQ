# Local setup and demonstration

[Project overview](../../README.md) · [Azure operations](operations.md)

Run commands in Git Bash from the repository root. On Linux replace each Windows activation path with the corresponding `bin/activate` path. Use separate environments for the two routes below.

## 1. Check the code without production data

Use Python 3.12, Git and Node.js 22. In Windows Git Bash use `py -3.12` in place of `python3.12` if needed.

```bash
git clone https://github.com/Bipinupadhyaya6/SemiconductorIQ.git
cd SemiconductorIQ
python3.12 -m venv .venv-ci
source .venv-ci/Scripts/activate
python -m pip install -r machine_learning/secom_api/requirements-ci.txt 'httpx>=0.27,<0.29'
python -m pip check
node --version
python tools/phase31/verify.py
deactivate
```

Look for a successful synthetic recovery and the Phase 31A pass message. This exercises the frontend, API, backend, packaging and a temporary database restore. It does not verify live Azure access or model accuracy. Keep the local environment out of Git.

## 2. Run the full console

If you already have a matching local model, monitoring reference and team report, skip to the account and launch step. Otherwise work in a fresh checkout. The original export used Python 3.15.2, NumPy 2.5.5, pandas 3.1.2 and scikit-learn 1.10.0. The CI environment has different versions.

Download [UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom) and put the two unmodified files in `data/raw/secom/`. Keep their original names, `secom.data` and `secom_labels.data`. Preserve line endings. Check that the Phase 5 and 6 reports exist under `machine_learning/evaluation/`.

### Terminal A · prepare local artifacts

Use the original ML interpreter for environment creation. The example uses the Windows Python launcher.

```bash
py -3.15 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt -r machine_learning/secom_api/requirements-api.txt
python -m pip check
python -m machine_learning.secom_api.export
python -m machine_learning.secom_api.drift
python -m uvicorn backend.secom_team:create_app --factory --host 127.0.0.1 --port 8013
```

Stop on any hash, feature or model mismatch. Compare the package versions with the [export guide](../../machine_learning/secom_api/README.md). Keep this temporary handoff server on loopback.

### Terminal B · verify the handoff

```bash
source .venv/Scripts/activate
python -m data_engineering.secom_handoff --port 8013
```

After verification stop Terminal A with Ctrl+C. The handoff writes the local team report used by the console.

### Account and launch

Create the account once. Enter a unique password of 15–256 characters when prompted. Skip account creation on later launches.

```bash
python -m backend.access create reviewer --display "Local Reviewer" --role admin
python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018
```

Visit [the local console](http://127.0.0.1:8018/console/) and sign in. The server serves JavaScript modules directly. For access roles see [team access](../phase18-access.md).

## Three-minute demonstration

1. In Analytics, show 17 failures in 235 records. Compare 23 reviews per model with 40 distinct combined reviews.
2. At 40 reviews in the simulator, confirm 4 found and 13 missed. Compare the historical ThreeWay experiment at the same workload.
3. In Investigations open `secom-001304`. Check classifier rank 8 and isolation rank 12. Expand an input and explain why its estimated contribution cannot prove causality.
4. Choose **Print case / PDF**. Check both model sections and the checklist. In Analytics choose **Print summary / PDF**. Verify that it reports the full validation period even after changing simulator settings.

If the API responds but reports are missing, check the application entry point and local artifacts. A failed monitoring reference requires rebuilding the drift cache with the matching bundle. A stale team report requires repeating the handoff. Do not bypass the consistency checks.
