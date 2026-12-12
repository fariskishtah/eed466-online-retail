# Online Retail Analysis – dashboard (Next.js)

Static, read-only dashboard for the EED466 Online Retail project. It renders **precomputed aggregate JSON** only; it never runs Python, Orange, model training or the full dataset, and offers no prediction form.

Stack: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Recharts 3. Lockfile: `package-lock.json` (commit it).

## Refresh workflow
```bash
# from the project root, with the Python venv active
python run_project.py --tests          # 1. regenerate all outputs and run checks
python -m src.export_dashboard         # 2. write aggregates to frontend/public/data and verified downloads to frontend/public/downloads
cd frontend && npm ci && npm run build # 3. build the site
```
`src.export_dashboard` writes only aggregates (no CustomerID, customer rows, raw invoices, XLSX files or models) and fails if an identifier key or NaN/Infinity token appears.

## Local use
```bash
cd frontend
npm ci
npm run dev        # http://localhost:3000
npm run typecheck && npm run lint && npm test && npm run build && npm start
```

## Configuration (all optional)
| Variable | Purpose |
|---|---|
| `NEXT_PUBLIC_BASE_PATH` | serve under a sub-path (leave unset on Vercel) |
| `NEXT_PUBLIC_DATA_BASE_URL` | load browser-side JSON (OLAP cube, basket rules) from another origin/path |

No secrets or server environment variables are needed.

## Data contract
Types for every JSON file are in `lib/types.ts`. Files: `overview`, `quality`, `olap`, `segments`, `classification`, `basket`, `methodology`, `meta`. Missing files produce an explicit “Data unavailable” state, never invented numbers.
