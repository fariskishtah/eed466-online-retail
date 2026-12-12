# EED466 Term Project – UCI Online Retail

Data-mining workflow: data audit → star-schema OLAP → RFM/K-means (+PCA) → 60-day repeat-purchase prediction with a C4.5-style tree and Orange CN2 → imbalance check → association rules.

## Run
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_project.py --tests          # downloads the data if absent, runs all stages, checks, pytest, writes outputs/run_manifest.json
python -m src.build_report             # report DOCX/MD (+PDF if Google Chrome is installed)
python -m src.build_presentation && python -m src.build_docs
```
The notebook `notebooks/EED466_Online_Retail.ipynb` calls the same stage functions. To use a local file instead of downloading, place the original `Online Retail.xlsx` in `data/raw/`.

## Layout
`config.yaml` (single configuration) · `run_project.py` · `src/` (modules) · `tests/` · `outputs/{figures,tables,rules,metrics}` · `data/processed` · `report/` · `presentation/` · `docs/`.

## Verified status (this run)
- Data: 541,909 rows × 8, SHA-256 `43465a06f2ccf7c8…`, 2010-12-01 to 2011-12-09.
- Programmatic checks passed: True (18 checks). pytest: {'returncode': 0, 'summary': '31 passed in 11.88s'}.
- Seeds: 42 everywhere. Versions are recorded in `outputs/run_manifest.json`.

## Honest notes
The C4.5 implementation is C4.5-*style* (see report §6.3 for differences). CN2 is Orange's. Imbalance is not meaningful in this target, so oversampling is only a sensitivity check. The raw data file is not redistributed here beyond the original download; the PPTX was generated programmatically and was not rendered visually.
