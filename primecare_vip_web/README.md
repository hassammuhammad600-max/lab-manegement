# PrimeCare VIP — Online Web Application Starter

A browser-based clinic management starter using FastAPI, HTML, CSS, JavaScript and SQLAlchemy. It is not a Windows EXE.

## Included in this starter
- Login page (single administrator account configured through environment variables)
- Permanent patient registration and sequential MR numbers
- Patient search and profile with visit history
- Date-based OPD visit entries under the same MR
- Independent lab / ultrasound / injection / walk-in service records
- Maternity bookings; 4-month booking automatically moves to Due / Unbooked after approximately 90 days; 7+ month bookings enter the due queue immediately
- Arrival-only recording for a due maternity booking without creating OPD or treatment
- Discharge record with server-side date and time, and case type
- Basic invoice/payment records, expenses, inventory, fixed/custom package definitions
- Operational summary and print view

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Set credentials before running (PowerShell example):

```powershell
$env:ADMIN_USERNAME="clinicadmin"
$env:ADMIN_PASSWORD="Use-A-Strong-Unique-Password"
$env:SESSION_SECRET="Use-A-Long-Random-Secret"
uvicorn app:app --reload
```

Open http://127.0.0.1:8000

Default values are only for local preview: username `admin`, password `ChangeMe123!`. Change them before any deployment.

## Deploy to Render
1. Push this folder to a private GitHub repository.
2. Create a Render Web Service and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. Add a managed PostgreSQL database and set `DATABASE_URL` to its internal connection string.
6. Add `ADMIN_USERNAME`, a strong `ADMIN_PASSWORD`, and a long random `SESSION_SECRET` as environment variables.
7. Enable HTTPS and restrict access to authorized staff.

A public URL is created by the hosting provider after deployment. This source ZIP does not itself create or host a live URL.

## Important production limitations
This is a functional starter, not a clinically or financially validated hospital system. Before real patient data is entered, add and test: per-user accounts and role permissions, audit logs, CSRF protection, secure cookie settings behind HTTPS, rate limiting, password hashing and reset, encrypted backups and restore tests, data retention/privacy policies, and independent security review. The starter currently uses one shared admin login.

The accounting area is only basic invoices, received amounts and expenses. It does not yet implement double-entry bookkeeping, supplier ledgers, payroll, pharmacy package issue/return/quarantine movement workflows, or audited financial statements. Inventory currently records stock additions only. Maternity 90-day automation is approximate (90 days rather than calendar-month arithmetic). Validate the clinical workflow with the clinic before use.
