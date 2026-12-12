# EED466 Term Project – UCI Online Retail

Data-mining workflow: data audit → star-schema OLAP → RFM/K-means (+PCA) → 60-day repeat-purchase prediction with a C4.5-style tree and Orange CN2 → imbalance check → association rules, published as a static dashboard.

- **Live dashboard:** https://eed466-online-retail.vercel.app
- **Final report:** `report/EED466_Technical_Report.pdf` (also DOCX and Markdown source) · **Slides:** `presentation/EED466_Presentation.pptx`

## Requirements
Python 3.11 (`.python-version`) and Node.js ≥ 20.9 (`frontend/package.json` engines). Google Chrome is needed only to render the report PDF.

## Run (dependency order)
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt   # exact versions used for the committed results (requirements.txt holds looser ranges)
python run_project.py --tests          # 1. analysis: downloads the data if absent, runs all stages, checks and pytest; writes outputs/run_manifest.json
python -m src.build_report             # 2. documents: report DOCX/MD (+PDF via headless Chrome)
python -m src.build_presentation && python -m src.build_docs
python -m src.export_dashboard         # 3. public assets: aggregate JSON + final PDF/PPTX into frontend/public
cd frontend && npm ci && npm test && npm run build   # 4. frontend build
```
Run the steps in this order: the export copies the documents built in step 2, and the frontend only reads `frontend/public`. The notebook `notebooks/EED466_Online_Retail.ipynb` calls the same stage functions. To use a local file instead of downloading, place the original `Online Retail.xlsx` in `data/raw/`.

## Deployment
The Vercel project `eed466-online-retail` is connected to this GitHub repository (production branch `main`, Root Directory `frontend`), so a push to `main` deploys the committed `frontend/public` assets. See `docs/DEPLOYMENT.md`.

## Layout
`config.yaml` (single configuration) · `run_project.py` · `src/` (modules) · `tests/` · `outputs/{figures,tables,rules,metrics}` · `data/processed` (not committed) · `report/` · `presentation/` · `docs/` · `frontend/` (Next.js dashboard).

## Verified status (this run)
- Data: 541,909 rows × 8, SHA-256 `43465a06f2ccf7c8…`, 2010-12-01 to 2011-12-09.
- Programmatic checks passed: True (18 checks). pytest: {'returncode': 0, 'summary': '31 passed in 11.52s'}.
- Seeds: 42 everywhere. Versions are recorded in `outputs/run_manifest.json`.

## Honest notes
- The C4.5 implementation is C4.5-*style* (see report §6.3 for differences). CN2 is Orange's CN2Learner (ordered rules). Imbalance is not meaningful in this target, so oversampling is only a sensitivity check.
- k = 2 has the highest silhouette; k = 3 was chosen for practical segmentation (report §5).
- Known nondeterminism: Orange CN2 trained on the *oversampled* training set can break ties differently between runs, so some cells of `outputs/tables/tuning_grid_validation.csv` for that unselected sensitivity variant vary slightly. Selected models, test metrics and significance results are reproduced exactly.
- The raw data file is not redistributed. The DOCX is generated with python-docx and was not paginated through Word; the PDF is the reviewed version.

## Contributors
- **Nour El-Din** — credited as a contributor at the project owner's request. This is a credit only (no itemised tasks) and does not grant repository access. The full group roster is not recorded here and still needs confirmation.
