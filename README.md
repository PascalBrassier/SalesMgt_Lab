# SalesManLab

**Learn to manage, not just to win.**

A team-level, English-language teaching companion for the Sim-u-sell sales management business game. Designed for Master's students in Marketing & Sales, by Pascal Brassier, Université Clermont Auvergne.

SalesManLab is independent of Sim-u-sell. It does not submit decisions to the game, access its accounts or use an external AI service. Students continue to play in Sim-u-sell, and record their reasoning and consolidated results here.

## What the application does

- Instructor creates independent cohorts (default: seven teams and eight rounds; adjustable to 1–30 teams and 1–24 rounds). Each team receives its own random access code. Create a second cohort whenever needed, with no mixing of records.
- One shared team workspace: Dashboard, Strategic plan, Sales force lab, Decision lab, Performance review, Learning portfolio, Board review.
- Before each round, teams document one to three major choices, evidence, rationale, expected outcome and confidence. Instructor controls the phase. Decisions cannot be edited while the review phase is open, and remain protected after a review exists.
- After each round, import the team's `.xlsx` workbook through assisted cell mapping, or type consolidated figures. Revenue and net profit are required; everything else is optional. The application calculates net margin, absolute forecast error, revenue per salesperson and gaps from optional targets. It flags forecast error above 20% (Sim-u-sell Student Manual, pp. 11–12).
- A five-question reflection, optional sales force diagnosis and optional competency checkpoint capture learning without entering individual salesperson records.
- Instructor overview: completion status, cross-team graphs, round comparison table, team-level decision and review inspection, private formative feedback and optional score out of 100. No automatic summative grade.
- Final portfolio: six skills, five behaviourally anchored self-assessment levels, evidence, instructive mistakes and transfer. Printable team report and instructor-only cohort CSV export.

## Deploy on GitHub and Render

### 1. GitHub

1. Sign in at <https://github.com/new> and create a repository named `salesmanlab`, preferably **Private**. Do not initialize it with a README if using the Git commands below.
2. Unzip the delivered archive. Upload **the contents** of the extracted `SalesManLab` folder to the repository root, so `app.py`, `render.yaml`, `requirements.txt` and `static/` are directly at the root. Include the hidden `.gitignore` file. GitHub's web interface supports uploading folders and files via **Add file → Upload files**. Alternatively, run:

```bash
cd SalesManLab
git init
git add .
git commit -m "Initial SalesManLab release"
git branch -M main
git remote add origin https://github.com/YOUR-ACCOUNT/salesmanlab.git
git push -u origin main
```

No secret, live database or student record belongs in GitHub.

### 2. Render (recommended: Blueprint)

1. Sign in at <https://dashboard.render.com/> and authorize access to your GitHub repository.
2. Choose **New → Blueprint** and select `salesmanlab`.
3. Render reads `render.yaml`, which provisions the Python web service and a small persistent PostgreSQL database, with internal-only database connections. It generates `SESSION_SECRET` and injects `DATABASE_URL` automatically.
4. When prompted, enter your own `ADMIN_PASSWORD` of at least 12 characters (prefer 20 or more random characters). Store it in a password manager. Do not publish it.
5. Review the service/database costs and region, then confirm the Blueprint. The supplied web and database plans are paid entry-level plans, not a free-only configuration. Review current prices before creating the resources. Keep both in the same region (prefer an EU region where available, such as Frankfurt). A persistent database is essential for retaining records across redeploys and across cohorts.
6. When deployment succeeds, open the actual `onrender.com` URL shown by Render. Sign in as **Instructor** using your password. There is no preset password or public demo account.

If Render's interface differs, use its official guides:
- FastAPI: <https://render.com/docs/deploy-fastapi>
- Blueprint: <https://render.com/docs/infrastructure-as-code>
- Blueprint YAML: <https://render.com/docs/blueprint-spec>
- Compute plans: <https://render.com/docs/compute-plans>

Manual fallback: create a PostgreSQL instance, then a Python Web Service connected to the repository, with the build command `pip install -r requirements.txt`, start command `uvicorn app:app --host 0.0.0.0 --port $PORT`, health endpoint `/health`, and set `DATABASE_URL` (internal PostgreSQL connection string), `SESSION_SECRET` (random 32+ characters), `ADMIN_PASSWORD` (12+ characters). Keep both in the same region and restrict public database access. The app intentionally refuses to run on Render without PostgreSQL or required secrets. Do not use local SQLite on Render's ephemeral filesystem.

### 3. Set up the first class

1. Create a cohort (for example, `Sales Management – November 2026`), seven teams, and your actual number of simulation rounds.
2. Under **Access & settings**, rename teams if useful and privately share each team's code with that team. Students select **Student team** on the sign-in page and enter the code. No individual accounts or email addresses are needed.
3. Leave the cohort in **Initial plan** until plans are recorded.
4. Before each simulation round, select the active round and **Pre-round decisions**, then Apply phase. Teams save their choices. Check completion in Overview.
5. Before results become available, change the phase to **Read-only / closed**. Run Sim-u-sell separately. Open **Post-round review** only after the result is available. Teams refresh the page, import results and save the review.
6. Inspect the relevant round in Overview or Team analysis. Publish feedback privately to each team. Then close the round and open decisions for the next one.
7. At the end select **Final portfolio**. After portfolios are submitted, choose **Read-only / closed**. Export a cohort CSV and optionally print each team's Board review to PDF using the browser's print dialog.
8. Next month, choose **All cohorts → Create a cohort**. Create the second group of seven teams. Keep the previous cohort unchanged and accessible only to its own team codes and instructor.

An instructor can reopen a phase to fix missing records, but reopening pre-round decisions after students have seen results can compromise the learning design. Once a review exists, the decision entry is protected even if the decision phase is reopened. A single active phase applies to all teams in one cohort; the other cohort is unaffected. Use one designated team recorder and one active browser when editing. Saving is explicit, not continuous autosave. Student sessions expire after 12 hours; sign out on shared devices.

## Importing Excel results

The original Sim-u-sell Excel export layout was not supplied. For reliability, the app supports **assisted mapping**, not an assumed proprietary layout.

- Use the `.xlsx` workbook for the correct quarter. If necessary, save older `.xls` files as `.xlsx` first. Save recalculated formulas in Excel: the app reads cached values, not Excel formulas.
- In Performance review, select the workbook and worksheet. Choose a target metric (e.g. Revenue), then click the relevant numeric cell in the preview. Repeat for the available metrics. The target selection advances after each click. Use the multiplier for $000 (×1,000) or a decimal share (×100). Verify each value in the input fields. For ambiguous text-formatted numbers, enter the value manually; native numeric Excel cells are preferable.
- For recurring imports, download the built-in blank template. Fill its Value column with round totals and save it. Upload it, then choose **Auto-fill matching metric labels**. This exact-label method is designed for the template; verify all data before saving. Other workbooks may require manual mapping. No need to edit every salesperson's data.
- Required: quarterly Revenue and Net profit. Optional: quarterly sales volume, aggregate forecast, headcount, share, sales force costs, gross profit, rank, employee/customer satisfaction. Enter percentages on the 0–100 scale for market share. For optional satisfaction scores, record the original scale and report definition. Use consistent definitions across rounds.
- Workbook upload limit: 8 MB compressed, 60 MB total uncompressed; previews limited to 25 worksheets, 2,000 rows and 100 columns per worksheet, and 20,000 populated cells total. Large files can be reduced to the relevant report first. Original files are processed in memory and are not retained on the server; only mapped values, typed notes and the optional evidence filename are stored.

## Formulas and interpretation

| Metric | Formula |
|---|---|
| Net profit margin | Net profit / revenue × 100 |
| Absolute forecast error | abs(team forecast − actual revenue) / actual revenue × 100 |
| Revenue per salesperson | Revenue / reported sales force size |
| Target gap | Actual − intended target |

Zero or missing denominator: ratio unavailable. Blank metrics remain blank. Avoid inferring causality from a trend or ranking. Compare the same quarter across teams; market ramp-up (10%, 50%, then normal market potential) and seasonality (90, 140, 120, 50) complicate comparisons over time. Source: Sim-u-sell Student Manual, February 2024, pp. 5, 11–12; Instructor Manual, 2019, p. 6.

## Run locally (optional)

Python 3.12+ recommended. Use a virtual environment and install `requirements.txt`. In local mode, SQLite is created automatically; this is only for local testing. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ADMIN_PASSWORD = "replace-with-your-long-password"
$env:SESSION_SECRET = (python -c "import secrets; print(secrets.token_hex(32))")
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ADMIN_PASSWORD='replace-with-your-long-password'
export SESSION_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))')
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. For persistent local sessions, preserve `SESSION_SECRET` outside the repository. To test the API in an isolated temporary local database, install `pytest` and `httpx`, then run `python -m pytest -q`.

## Pre-class checklist and data handling

- Verify the live Render deployment, sign-in, a test cohort, a representative actual results workbook, one review and CSV export **before** distributing real access codes. Test the PostgreSQL-backed deployment rather than assuming the local SQLite test covers it.
- Keep the instructor password and team codes private. Team codes authorize access to that team's records. The app uses signed, HTTP-only session cookies, role checks, private team views, same-origin protections and a simple login rate limiter. Do not treat this as a security-audited production system or store sensitive data.
- Use team identifiers only; discourage student names, e-mail addresses or personal data in free text. Export files may include students' free text, so handle them accordingly. Check university rules, data processing terms, region and retention requirements before hosting teaching data.
- Export each cohort periodically and use the managed database backup facilities. There is no in-app delete function in this release to avoid accidental loss. At the end of the retention period, the instructor/hosting administrator can remove a cohort from the database (delete its entries, then teams, then the cohort, in a transaction) or delete the entire database after exporting the required records. Review university retention rules before doing this.
- The app is intentionally small: no live synchronization between multiple editors, no external AI calls, no connection to Sim-u-sell, no proprietary workbook parser and no automated competence grade. It provides team-level evidence, not individual assessment.

## Pedagogical foundations

Anderson, E., & Oliver, R. L. (1987). Perspectives on behavior-based versus outcome-based salesforce control systems. *Journal of Marketing, 51*(4), 76–88.

Hattie, J., & Timperley, H. (2007). The power of feedback. *Review of Educational Research, 77*(1), 81–112.

Kolb, D. A. (1984). *Experiential learning*. Prentice Hall.

Schön, D. A. (1983). *The reflective practitioner*. Basic Books.

Sim-u-sell Academic Publishing. (2019). *Sim-u-sell instructor manual*.

Sim-u-sell Academic Publishing. (2024). *Sim-u-sell student manual* (February 2024).

Vroom, V. H. (1964). *Work and motivation*. Wiley.

Walker, O. C., Jr., Churchill, G. A., Jr., & Ford, N. M. (1977). Motivation and performance in industrial selling: Present knowledge and needed research. *Journal of Marketing Research, 14*(2), 156–168.

The developmental rubric is a teaching proposal, not a validated scale. Sim-u-sell is a separate product; the manuals are not redistributed here.
