# Vercel deployment

**Live:** https://eed466-online-retail.vercel.app (public, no login).

## Project settings (Vercel project `eed466-online-retail`)
| Setting | Value |
|---|---|
| Git repository | `fariskishtah/eed466-online-retail` (GitHub), production branch `main` |
| Framework preset | Next.js |
| Root Directory | `frontend` |
| Install / build | `npm ci` / `npm run build` |
| Node.js | 20.9 or newer (project uses 26.x) |
| Environment variables | none |

`frontend/vercel.json` adds a 1-hour cache header on `/data/*`.

## Release workflow
1. Run the pipeline in the order in the root README (analysis → documents → `python -m src.export_dashboard` → frontend tests/build).
2. Commit everything, including `frontend/public/data` and `frontend/public/downloads`, and push to `main`. Vercel builds the pushed commit from `frontend/`.
3. Check the live site: all seven pages, OLAP filters, rule tables, and the PDF/PPTX downloads (compare the downloaded PDF's SHA-256 with `frontend/public/data/methodology.json`).

Because the Root Directory is `frontend`, a manual CLI deploy must be run from the repository root (`npx vercel --prod`), not from inside `frontend/`.

## What is published
Only `frontend/` is built. `.venv`, `data/`, `outputs/`, notebooks and Python sources are outside the root directory. `frontend/public` contains aggregate JSON (about 1 MB, no customer or invoice identifiers; checked by `frontend/tests/data-contract.test.ts`) and the final report PDF and presentation, scanned for e-mail addresses, local paths and placeholders by the export step.
