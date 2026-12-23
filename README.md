# SemiconductorIQ

**Predictive quality review for semiconductor manufacturing**

[Setup](docs/guide/setup.md) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Azure operations](docs/guide/operations.md) · [Team](#team)

SemiconductorIQ helps a quality engineer decide which records to inspect when review capacity is limited. It ranks sensor records by failure score and anomaly score, compares the resulting queues, and shows the evidence behind four historical failures.

**What did 40 reviews buy?** Across 235 historical records, the combined queue caught 4 of 17 known failures. It missed 13. Keep a human in charge of investigation and disposition. The project is an academic prototype and does not authorize product release or equipment changes.

![Model comparison lab showing five historical failures found by ThreeWay and four by the merged queue at 40 reviews](docs/guide/lab.webp)

*The comparison lab displays saved experiments. Selecting a strategy leaves the active scoring models unchanged.*

## Try the console

Follow the [local setup guide](docs/guide/setup.md) to run tests without data or start an authenticated console with the original SECOM files.

| Question | Where to look |
|---|---|
| How many failures could we catch with a fixed budget? | **Analytics** compares strategies at equal workloads and shows the expected result of random selection. |
| Why did a record enter the queue? | **Investigations** shows signed SHAP estimates, missing inputs, drift context and suggested checks. |
| What changed between periods? | **Sensor drift** compares median readings and missing rates against training. |
| How do we review a new batch? | **Batch prediction** checks the CSV schema and ranks records. **History** retains results for later review. |
| How do we share findings? | Use the case or quality summary print controls and choose **Save as PDF**. |
| Is the service healthy? | Administrators can review sampled latency, CPU, available memory, disk usage and alerts in **System health**. |

<details>
<summary>See the review budget simulator and daily failure chart</summary>

![At 210 reviews, merged ranks catch 16 of 17 failures while random review averages 15.19](docs/guide/budget.png)

At 210 reviews, recall reaches 94.1% by inspecting 89.4% of all records. Always report the workload alongside recall.

![Daily validation failure rates from September 26 through October 5, 2008](docs/guide/daily.webp)

The boundary days are partial. The wafer view elsewhere in the console is schematic because SECOM does not supply die coordinates.

</details>

## Architecture

```mermaid
flowchart TB
    U[Quality engineer] -->|HTTPS| N[NGINX]
    N --> A[FastAPI on Uvicorn]
    A --> UI[Quality console]
    A --> S[Scoring and ranking]
    A --> E[Case evidence and checks]
    A --> DB[(SQLite accounts, reviews and batches)]
    D[Verified SECOM files] --> P[Offline training and validation]
    P --> M[Versioned model bundle]
    P --> R[Saved reports and drift reference]
    M --> S
    R --> E
    S --> Q[Human review queue]
    E --> Q
```

The local entry point serves the console and API from the same origin. Azure adds HTTPS termination and a production gateway. The application reads local model files. An optional local AI service can prioritize saved checks when requested. The signed release process updates application code separately from databases, dependencies and model artifacts.

| Layer | Implementation |
|---|---|
| Data engineering | Python, pandas and NumPy. Source hashes, time-based splits and sensor-order checks |
| Machine learning | scikit-learn histogram gradient boosting and Isolation Forest. XGBoost and LightGBM are offline experiments |
| Application | FastAPI, Pydantic, Uvicorn and SQLite |
| Interface | JavaScript modules, HTML, CSS and SVG served directly by FastAPI |
| Delivery | GitHub Actions, Azure OIDC, private Blob Storage, an Ubuntu VM, NGINX and systemd |

## Evaluation

The two source files contain 1,567 records. The application expects **590 ordered sensor columns** from `sensor_000` to `sensor_589`. Labels and timestamps are separate. The chronological split uses 1,096 training records, 235 validation records and 236 reserved test records.

### Historical validation · 26 September–5 October 2008

| Strategy | Reviewed | Found | Missed | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Classifier | 23 | 2 | 15 | 8.7% | 11.8% |
| Isolation Forest | 23 | 3 | 14 | 13.0% | 17.6% |
| Combined lists | 40 | 4 | 13 | 10.0% | 23.5% |

Six records appeared in both lists, including one failure. Combining the lists required 17 additional reviews to catch one more failure than Isolation Forest alone. The models rank records on different scales. Their scores are not calibrated probabilities.

**Separate test result.** The classifier found 1 of 9 failures at 23 reviews on the 236-record test period. The combined strategy has no equivalent test result here. The test period has already been examined.

**Offline experiments.** [Model comparison](tools/phase38/README.md), [feature engineering](tools/phase39/README.md) and [ranking stability](tools/phase40/README.md) reuse development data. In the primary run, ThreeWay tied the existing merge at 23 reviews and caught 5 instead of 4 at 40. This exploratory difference needs confirmation on fresh labeled batches, including unflagged records.

**Interpretation.** SHAP estimates describe how inputs moved a score. Drift describes a population. Neither identifies a physical cause. Review measurement logs and independent process evidence before acting.

## Team

Responsibilities follow the [contribution guide](CONTRIBUTING.md).

| Member | Area | Responsibility |
|---|---|---|
| Dinesh | Backend and agents | API integration, investigation logic and evidence checks |
| Amit | Data engineering | Ingestion, validation and data handoff |
| Bipin | Machine learning | Feature engineering, model evaluation and explainability |
| Gourav | Full stack and DevOps | Console, integration testing and deployment |

## Data and licensing

McCann, M. and Johnston, A. (2008). [SECOM](https://doi.org/10.24432/C54305). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The application derives aggregate results and charts from the source data.

Project code is distributed under the [MIT license](LICENSE). Keep raw datasets, local bundles, databases, credentials and backups outside commits.
