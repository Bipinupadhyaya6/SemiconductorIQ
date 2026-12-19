<div align="center">

# SemiconductorIQ

### An AI-Driven Data Engineering and Predictive Quality Intelligence Platform for Semiconductor Manufacturing

**Manufacturing data → quality prediction → explainable investigation**

![Status](https://img.shields.io/badge/status-initial%20development-0F766E?style=flat-square)
![Python](https://img.shields.io/badge/planned-Python-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/planned-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/planned-React-20232A?style=flat-square&logo=react)
![Machine Learning](https://img.shields.io/badge/focus-Machine%20Learning-6D28D9?style=flat-square)

[Overview](#overview) · [Architecture](#architecture) · [Technology](#technology-stack) · [Team](#team) · [Getting Started](#getting-started)

</div>

---

## Overview

SemiconductorIQ is an academic engineering project aimed at improving manufacturing quality intelligence through data engineering, predictive machine learning and AI-assisted investigation.

**Problem statement:** Semiconductor manufacturing generates large volumes of production, sensor and inspection data. It is difficult to identify patterns associated with defects, predict quality failures and investigate contributing factors efficiently.

**Proposed solution:** Build a platform that ingests and validates manufacturing records, predicts pass/fail outcomes, highlights anomalies and provides evidence-based investigation reports for human review.

**Innovation:** Integrate reproducible data pipelines, model evaluation, explainability, simulated streaming and AI-assisted investigation in one end-to-end system. Distributed processing and multi-agent orchestration are planned extensions after the MVP is validated.

## Project objectives

- Ingest, validate and prepare semiconductor manufacturing data.
- Develop and evaluate predictive quality models on imbalanced data.
- Identify unusual measurements and explain factors associated with predictions.
- Present quality trends, prediction results and investigation reports.
- Support reproducible experiments, testing and collaborative development.

## Architecture

```mermaid
flowchart TD
    A["SECOM dataset"] --> B["Ingestion and validation"]
    B --> C["Processed dataset"]
    C --> D["Training and evaluation"]
    D --> E["Versioned prediction model"]
    C --> F["FastAPI backend"]
    E --> F
    F --> G["React dashboard"]
    F --> H["Planned AI investigation agents"]
    H --> G
    I["Planned streaming and distributed processing"] -.-> B
```

The diagram describes the intended architecture, not a claim that all components are implemented. See [architecture notes](docs/architecture.md) for module boundaries.

## Technology stack

| Layer | MVP | Later extension |
|---|---|---|
| Data engineering | Python, Pandas, CSV | Kafka, Spark, Airflow |
| Storage | Processed CSV, optional PostgreSQL | Database-backed pipelines |
| Machine learning | scikit-learn, NumPy | XGBoost, MLflow |
| Explainability | Feature analysis | SHAP |
| Backend | FastAPI, Pydantic | Expanded services |
| AI investigation | Evidence rules | LangGraph and LLM integration |
| Frontend | React, Vite, Tailwind CSS | Interactive analytics |
| DevOps | Git, GitHub, automated tests | Docker and GitHub Actions |

## Dataset

Start with the **UCI SECOM dataset**, a public semiconductor manufacturing dataset containing 1,567 records and 591 measured features, with pass/fail labels and timestamps. It includes missing values and an imbalanced target.

- Dataset: [UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom)
- Citation: McCann, M. & Johnston, A. (2008). SECOM. UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C54305).
- License: CC BY 4.0; preserve attribution when redistributing the data.

Sensor names are anonymized, so model associations cannot establish physical manufacturing root causes. AI-generated recommendations must be framed as hypotheses and reviewed by people.

See the [data dictionary](docs/data-dictionary.md) and [API contract](docs/api-contract.md).

## Repository structure

```text
SemiconductorIQ/
├── backend/               # FastAPI prediction and data APIs
├── agents/                # AI-assisted investigation
├── data_engineering/      # Ingestion, validation, transformation
├── machine_learning/      # EDA, training, evaluation
├── frontend/              # React quality dashboard
├── infrastructure/        # Containerization and deployment
├── data/
│   └── sample/            # Small authorized sample data
├── docs/
│   ├── architecture.md
│   ├── data-dictionary.md
│   └── api-contract.md
├── tests/
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

## Team

| Member | Role | Responsibilities |
|---|---|---|
| **Dinesh** | Backend & AI Agents Engineer | API contracts, backend, model integration, investigation agents |
| **Amit** | Data Engineer | Dataset ingestion, cleaning, validation, ETL |
| **Bipin** | Machine Learning Engineer | EDA, feature engineering, model training and evaluation |
| **Gourav** | Full-Stack & DevOps Engineer | Dashboard, API integration, testing, deployment |

## Development status

- [x] Shared repository created
- [x] Initial directory structure created
- [x] Initial development issues created
- [ ] Collaborator access verified for all members
- [ ] Data ingestion and validation implemented
- [ ] Baseline model trained and evaluated
- [ ] Backend health and prediction endpoints implemented
- [ ] Frontend dashboard implemented
- [ ] End-to-end MVP tested
- [ ] Explainability and AI investigation integrated
- [ ] Simulated streaming and distributed processing evaluated
- [ ] Deployment and final demonstration

## Getting started

Prerequisites: Git, Python 3.11 or later (team to confirm one version), Node.js LTS, and a GitHub account with collaborator access.

```bash
git clone https://github.com/Bipinupadhyaya6/SemiconductorIQ.git
cd SemiconductorIQ
git status
```

This repository is in initial development. Module-specific dependency installation and run commands will be documented once the respective modules exist. Do not assume the backend, frontend or training pipelines can run yet.

## Contribution workflow

Every task must have a GitHub issue. Develop on a task-specific branch, test the changes, and open a pull request to `main` for review. See [CONTRIBUTING.md](CONTRIBUTING.md).

[Open project issues](https://github.com/Bipinupadhyaya6/SemiconductorIQ/issues)

## License

See the repository's [LICENSE](LICENSE) for the project code license. Third-party datasets retain their respective licenses.
