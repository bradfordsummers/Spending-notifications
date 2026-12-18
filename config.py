"""Central configuration, loaded from environment variables.

Locally, values are read from a .env file (see .env.example).
In GitHub Actions, they come from repository Secrets.
"""
import os

from dotenv import load_dotenv

# Load .env when running locally. In CI there is no .env file and this is a no-op.
load_dotenv()


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(
            f"Missing required environment variable: {name}\n"
            f"Set it in your .env file (local) or in GitHub repo Secrets (cloud)."
        )
    return value


# --- Plaid ---
PLAID_CLIENT_ID = os.environ.get("PLAID_CLIENT_ID", "")
PLAID_SECRET = os.environ.get("PLAID_SECRET", "")
# "sandbox" for testing with fake data, "production" for your real BoA card.
PLAID_ENV = os.environ.get("PLAID_ENV", "sandbox").lower()
# Saved by link_card.py after you connect the card once.
PLAID_ACCESS_TOKEN = os.environ.get("PLAID_ACCESS_TOKEN", "")

# --- Delivery: email-to-SMS gateway ---
# We email each carrier's SMS gateway and it arrives as a normal text.
# EMAIL_FROM is a Gmail address; EMAIL_APP_PASSWORD is a Gmail App Password
# (not your normal login password — see README).
EMAIL_FROM = os.environ.get("EMAIL_FROM", "")
EMAIL_APP_PASSWORD = os.environ.get("EMAIL_APP_PASSWORD", "")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "465"))
# Comma-separated carrier gateway addresses. Examples:
#   T-Mobile:  5551234567@tmomail.net
#   AT&T:      5551234567@txt.att.net
#   Verizon:   5551234567@vtext.com
SMS_GATEWAYS = [
    a.strip() for a in os.environ.get("SMS_GATEWAYS", "").split(",") if a.strip()
]

# --- Delivery channel ---
# "email" (carrier gateways above) or "twilio" (needs an approved A2P campaign).
DELIVERY_CHANNEL = (os.environ.get("DELIVERY_CHANNEL") or "email").strip().lower()

# --- Delivery: Twilio ---
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
# The Messaging Service tied to the A2P campaign (starts with MG).
TWILIO_MESSAGING_SERVICE_SID = os.environ.get("TWILIO_MESSAGING_SERVICE_SID", "")
# Comma-separated E.164 numbers, e.g. +15551234567,+15557654321
SMS_TO = [n.strip() for n in os.environ.get("SMS_TO", "").split(",") if n.strip()]
# First line of every Twilio text. Keep it matching the A2P campaign samples.
SMS_PROGRAM_NAME = "Spending Notifications"

# --- Budget & schedule ---
# Credit-card budget = the household's ~$9,000/mo minus ~$2,400 daycare, which
# hits a separate debit card this tool doesn't track. So the card goal is $6,600.
MONTHLY_BUDGET = float(os.environ.get("MONTHLY_BUDGET", "6600"))
TIMEZONE = os.environ.get("TIMEZONE", "America/Los_Angeles")
# Local time (HH:MM) the text should arrive. Noon, not morning: the bank
# sends Plaid most of a day's charges sometime the next morning, so a text
# built overnight only listed one or two of "yesterday's" purchases.
DELIVERY_TIME = os.environ.get("DELIVERY_TIME") or "12:00"
_h, _m = DELIVERY_TIME.split(":")
DELIVERY_HOUR, DELIVERY_MINUTE = int(_h), int(_m)
# Don't build the report before this local time (fresh data matters more than
# hitting the minute). A run between this and ~15 min before DELIVERY_TIME
# hands the text to Twilio's scheduler for DELIVERY_TIME; a later run sends
# right away.
BUILD_FROM = os.environ.get("BUILD_FROM") or "10:30"
_h, _m = BUILD_FROM.split(":")
BUILD_FROM_HOUR, BUILD_FROM_MINUTE = int(_h), int(_m)
# How many hours past DELIVERY_TIME a late run will still send (GitHub runs
# scheduled jobs hours late and drops many; the per-day .sent-marker keeps it
# to one text).
DELIVERY_WINDOW_HOURS = int(os.environ.get("DELIVERY_WINDOW_HOURS", "10"))
# Comma-separated addresses that get the detailed monthly report email
# (sent from EMAIL_FROM on the 2nd). Empty = no email.
REPORT_EMAIL_TO = [
    a.strip() for a in os.environ.get("REPORT_EMAIL_TO", "").split(",") if a.strip()
]
# Force a report type: "daily", "weekly" or "monthly". Empty/"auto" = by date.
REPORT = (os.environ.get("REPORT") or "auto").strip().lower()
# YYYY-MM-DD: build reports as if today were this date (dry-run testing).
AS_OF = (os.environ.get("AS_OF") or "").strip()
# If "1", build the report and print it instead of sending anything.
DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"
# If "1", send only the monthly email, no text (manual tests).
EMAIL_ONLY = os.environ.get("EMAIL_ONLY", "0") == "1"
# True inside GitHub Actions, whose logs are public for this repo.
IN_CI = os.environ.get("GITHUB_ACTIONS") == "true"
# If "1", skip the delivery-window guard (used for manual test runs).
FORCE_SEND = os.environ.get("FORCE_SEND", "0") == "1"
# When set, a successful scheduled send writes this file. The workflow caches
# it per day so the backstop runs know the report already went out and don't
# send a duplicate. Empty for local runs (no dedupe needed).
SENT_MARKER_FILE = os.environ.get("SENT_MARKER_FILE", "")


def require_plaid():
    return _require("PLAID_CLIENT_ID"), _require("PLAID_SECRET")
