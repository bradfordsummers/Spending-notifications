# Spending Notifications

Texts one summary a day about spending on the Bank of America Alaska Airlines
card vs a **$6,600/month** card budget. Live since 2026-07-22.

| Day | Text |
|-----|------|
| Most days | Short daily: money left, days to go, % of budget, month total, yesterday |
| Mondays | Weekly: last Mon-Sun total and its % of the monthly budget, month-to-date %, top 10 purchases, top 10 vendors by visits |
| The 2nd | Monthly: last month vs budget, top 10 purchases, top 10 vendors. Plus a detailed HTML email with a CSV of every transaction to `REPORT_EMAIL_TO` |
| The 16th | That day's usual text, plus the same detailed email for the 1st-15th, compared with the 1st-15th of last month |

The 2nd, not the 1st, because BoA data lands about a day late. One text per
day either way (the A2P campaign registers ~1 msg/day, no links).

```
Spending Notifications
$2,508 left
12 days to go
62% of $6,600 budget
This month: $4,092
Yesterday: $247.83
```

**Stack:** Plaid (transactions) → GitHub Actions cron → Twilio SMS (A2P 10DLC). No server, no database, no app.

## Layout

| File | Purpose |
|------|---------|
| `daily_report.py` | The job: pick today's report, fetch, send. Entry point. |
| `reports.py` | Spend rules and the daily/weekly/monthly text + monthly and mid-month email builders. |
| `notify.py` | Delivery. Only file that knows about channels. |
| `config.py` | Env vars (`.env` locally, repo Secrets in CI). |
| `plaid_client.py` | Builds the Plaid API client. |
| `link_card.py` | One-time card linking; prints `PLAID_ACCESS_TOKEN`. |
| `relink.py` + `.github/workflows/relink.yml` | Fix `ITEM_LOGIN_REQUIRED`: Actions → "Repair bank connection" emails a reconnect link to `docs/relink.html` (Plaid update mode, same token, no secret changes). Hosted Link errors on this account — don't switch to it. |
| `.github/workflows/daily.yml` | Cloud scheduler. |
| `docs/` | GitHub Pages (privacy/terms/opt-in). The opt-in page and policies the A2P campaign points at — keep them live. |

## Design decisions worth knowing

**Delivery: Twilio (A2P campaign approved Nov 2026), email-to-SMS fallback.**
`DELIVERY_CHANNEL` picks the path (`twilio`, or `email` if the secret is unset).
Twilio A2P 10DLC was rejected several times (30034 -> 30909 -> 30886, then
"appears to be P2P") until `docs/` was rewritten as an automated alert program
with a START-keyword opt-in; approved on resubmission. Twilio secrets:
`DELIVERY_CHANNEL=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`,
`TWILIO_MESSAGING_SERVICE_SID` (the MG... service the campaign is attached to,
with the 10DLC number in its sender pool), and `SMS_TO` (E.164, comma-separated).
Each recipient should text START to the number once (the registered opt-in);
anyone who replies STOP gets error 21610 until they text START again. The sender
waits up to 60s for the carrier status, so a rejected text (e.g. 30034) fails
the run and gets retried instead of being logged as "queued". Stdlib only, no
SDK. Email-to-text via Gmail SMTP still works as a fallback (Verizon
`@vtext.com` bounces since Nov 2026; T-Mobile `@tmomail.net` still delivers).

**Arrives at 08:30 via Twilio's scheduler.** GitHub cron runs hours late
(5�7h observed) and sometimes drops runs, so it can't hit a time of day. The
workflow runs hourly overnight (Pacific); the first run to get going builds
the report and creates the Twilio message with `ScheduleType=fixed` and
`SendAt` = today's `DELIVERY_TIME` (default `08:30`, override with a
`DELIVERY_TIME` repo variable). It then writes `.sent-marker`, cached per day,
so the later runs skip. A run that only starts within 15 min of, or after, the
delivery time sends right away (until `DELIVERY_WINDOW_HOURS` past it). A
scheduled text's carrier result isn't known until 08:30, so check Twilio's
message log if one ever doesn't arrive. On the 2nd and 16th the email goes out
when the run happens (overnight); only the text waits for 08:30.

**Logs are public, so reports aren't printed in CI.** The repo is public (needed
for the GitHub Pages opt-in site the A2P campaign points at), so Actions logs
are too. Scheduled runs only log "sent" lines with masked recipients. To see a
report on real data, run the workflow by hand with `dry_run` and `preview_key`
(a base64 RSA public key): the output is printed encrypted to that key. Digits
in it are swapped for symbols because GitHub masks any text equal to a secret,
and a one-digit secret would mangle the base64. Decrypt with the private key: `tr '~!@#%^&*_-'
'0-9' | base64 -d`, then `openssl pkeyutl -decrypt` for the AES key and
`openssl enc -d -aes-256-cbc -pbkdf2` for the body.

**"Yesterday" is often incomplete.** Plaid refreshes BoA only ~once/day on its
own schedule, so at 8 AM yesterday's charges may not have landed. Accepted
tradeoff — the fix needs the paid `transactions_refresh` add-on (~$3-4/mo), which
was considered and declined. MTD stays correct as data arrives.

**Budget is $6,600, not $9,000.** The household budget is ~$9,000/mo, but the
~$2,400 daycare charge hits a separate debit card this tool doesn't track, so the
tracked credit-card goal is $6,600 (set via the `MONTHLY_BUDGET` secret).

**Spend excludes transfers and card payments; counts Venmo and BNPL.** Counts
positive amounts, skipping `TRANSFER_IN` / `TRANSFER_OUT` / `LOAN_PAYMENTS` (a $6,000
card payment once posted as a *positive* transfer and was counted as spending),
except Venmo-style app payments (`TRANSFER_OUT_TRANSFER_OUT_FROM_APPS`) and
Afterpay/Klarna (`LOAN_PAYMENTS_BNPL`), which pay for real purchases and do count.

**Month = purchase date, not posted date.** A charge counts on the day it was
bought (`authorized_datetime`/`authorized_date`). So totals differ from the BoA
statement at month edges (e.g. a Sept 29 purchase posting Oct 2 counts in Sept).
Reconciled against a BoA CSV export 2026-10-21: matches to the penny once those
two effects and pending charges are accounted for. Same rule for the 1st/16th reports.

**ASCII only in the message.** Keeps SMS in GSM-7 (160 chars/segment vs 70 for
Unicode).

## Setup

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env    # then fill it in
python link_card.py       # once — prints PLAID_ACCESS_TOKEN into .env
FORCE_SEND=1 python daily_report.py    # test (sends)
$env:DRY_RUN=1; $env:REPORT='weekly'; python daily_report.py   # preview, sends nothing
```

Push secrets to the cloud with `gh secret set -f .env`.

Plaid needs the product literally named **Transactions** (not Enrich) enabled in
production, plus Data Transparency Messaging configured under
`dashboard.plaid.com/link/data-transparency-v5`.

## Gotchas

- **Multiple sessions touch this repo.** Always `git fetch` and check
  `origin/main` before assuming local is current.
- Folder lives in OneDrive. If Git misbehaves on sync, the GitHub repo is the
  source of truth.
- `.env` is gitignored and has never been committed — repo is public.
