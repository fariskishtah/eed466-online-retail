# Vercel deployment (prepared, NOT deployed)

Do not deploy until the project owner approves.

## Project settings
| Setting | Value |
|---|---|
| Framework preset | Next.js |
| Root Directory | `frontend` |
| Install command | `npm ci` |
| Build command | `npm run build` |
| Output directory | default (`.next`) |
| Node.js version | 20.x or newer (24.x fine) |
| Environment variables | none required |

`frontend/vercel.json` already sets these and a 1-hour cache header on `/data/*`.

## Steps (after approval)
1. Run the refresh workflow (`frontend/README.md`) so `frontend/public/data` and `frontend/public/downloads` are current.
2. Import the repository in Vercel, set **Root Directory = frontend**, keep the defaults above, deploy. (CLI alternative: `cd frontend && npx vercel` for a preview deployment.)
3. Open the preview URL and check all seven pages, the OLAP filters, the rule tables and the download links.

## What is published
Only `frontend/` is deployed. `.venv`, `data/`, `outputs/`, notebooks and the Python sources are outside the root directory. `frontend/public` contains aggregate JSON (~1 MB total) and two documents: the technical report (labelled *draft* because its cover has a group-names placeholder) and the presentation. Replace the placeholder in `src/build_report.py`/`src/build_presentation.py`, rebuild and re-export to publish them as final.
