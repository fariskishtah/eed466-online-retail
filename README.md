# EED466 Term Project – UCI Online Retail

Data-mining workflow: data audit → star-schema OLAP → RFM/K-means (+PCA) → 60-day repeat-purchase prediction with a C4.5-style tree and Orange CN2 → imbalance check → association rules, published as a static dashboard.

- **Live dashboard:** https://eed466-online-retail.vercel.app
- **Final report:** `report/EED466_Technical_Report.pdf` (also DOCX and Markdown source) · **Slides:** `presentation/EED466_Presentation.pptx`

## Requirements
Python 3.11 (`.python-version`). Node.js ≥ 20.9 only for the dashboard (`frontend/package.json` engines).

## Run
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt   # exact versions used for the committed results (requirements.txt holds looser ranges)
python run_project.py --tests          # downloads the data if absent, runs all stages, checks and pytest; writes outputs/
```
`run_project.py` runs the analysis in six stages, one per report section: data understanding, preprocessing, OLAP, clustering, classification, association. Each stage is a function in `run_project.py` that calls the modules in `src/`. The notebook `notebooks/EED466_Online_Retail.ipynb` calls the same stage functions one by one and shows their results. To use a local file instead of downloading, place the original `Online Retail.xlsx` in `data/raw/`.

The report (`report/`) and slides (`presentation/`) are final documents written from these outputs. The dashboard reads the saved JSON in `frontend/public/data` (`cd frontend && npm ci && npm test && npm run build`).

## Deployment
The Vercel project `eed466-online-retail` is connected to this GitHub repository (production branch `main`, Root Directory `frontend`), so a push to `main` deploys the committed `frontend/public` assets. See `docs/DEPLOYMENT.md`.

## Layout
`config.yaml` (single configuration) · `run_project.py` · `src/` (modules) · `tests/` · `outputs/{figures,tables,rules,metrics}` · `data/processed` (not committed) · `report/` · `presentation/` · `docs/` · `frontend/` (Next.js dashboard).

## Verified status (this run)
- Data: 541,909 rows × 8, SHA-256 `43465a06f2ccf7c8…`, 2010-12-01 to 2011-12-09.
- Programmatic checks passed: True (17 checks). pytest: 25 passed.
- Seeds: 42 everywhere. Versions are recorded in `outputs/run_manifest.json`.

## Honest notes
- The C4.5 implementation is C4.5-*style* (see report §6.3 for differences). CN2 is Orange's CN2Learner (ordered rules). Imbalance is not meaningful in this target, so no treatment is applied.
- k = 2 has the highest silhouette; k = 3 was chosen for practical segmentation (report §5).
- The raw data file is not redistributed. The PDF is the reviewed version of the report.

## Group members
- Faris Kishtah
- Nour El-Din
- Abdelrahman Fawzy
- Abdelrahman Kamel
- Abraam Albert
- Mohamed Ashraf

Listing a group member here does not grant repository access.
