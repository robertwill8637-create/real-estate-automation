"""Create Gmail DRAFT emails to listing agents with each LOI attached.

Drafts (not auto-send) so you review every offer before it goes out. Once you
trust the pipeline, switch create_draft() to send.

Setup (one time):
  1. pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
  2. In Google Cloud Console: create an OAuth client (Desktop app), enable the
     Gmail API, download credentials.json into the project root.
  3. First run opens a browser to authorize; a token.json is saved for reuse.

Reads output/tracking.csv (rows with Status == 'Draft') and drafts one email per
row, attaching output/lois/<LOIFile>.
"""
import os, csv, base64, mimetypes
from email.message import EmailMessage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]

SUBJECT = "Cash Offer - {address}"
BODY = """Hi {agent_first},

Please find attached a Letter of Intent from {entity} to purchase {address}
for {offer}, all cash, with a quick {closing_days}-day close.

We're an active local cash buyer and can close reliably. The LOI has the full
terms; happy to discuss or adjust. Look forward to hearing from you.

Thank you,
{entity}
{phone}
{email}
"""


def _service():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = None
    tok = os.path.join(ROOT, "token.json")
    if os.path.exists(tok):
        creds = Credentials.from_authorized_user_file(tok, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                os.path.join(ROOT, "credentials.json"), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(tok, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def _money(n):
    return "$" + format(int(n), ",d")


def draft_all(cfg):
    import json
    b, t = cfg["buyer"], cfg["terms"]
    svc = _service()
    path = os.path.join(OUT, "tracking.csv")
    if not os.path.exists(path):
        raise SystemExit("No output/tracking.csv - run `python src/run.py lois` first.")
    rows = list(csv.DictReader(open(path)))
    n = 0
    for r in rows:
        if r.get("Status") != "Draft":
            continue
        agent_first = (r["Agent"].split() or [""])[0]
        msg = EmailMessage()
        msg["To"] = r["AgentEmail"]
        msg["Subject"] = SUBJECT.format(address=r["Address"].title())
        msg.set_content(BODY.format(
            agent_first=agent_first, entity=b["entity"], address=r["Address"].title(),
            offer=_money(r["Offer"]), closing_days=t["closing_days"],
            phone=b["phone"], email=b["email"]))
        loi = os.path.join(OUT, "lois", r["LOIFile"])
        if os.path.exists(loi):
            ctype, _ = mimetypes.guess_type(loi)
            maintype, subtype = (ctype or "application/pdf").split("/", 1)
            with open(loi, "rb") as fh:
                msg.add_attachment(fh.read(), maintype=maintype, subtype=subtype,
                                   filename=r["LOIFile"])
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        svc.users().drafts().create(userId="me", body={"message": {"raw": raw}}).execute()
        n += 1
        print(f"  Drafted -> {r['AgentEmail']}  ({r['Address'].title()}  {_money(r['Offer'])})")
    print(f"\nCreated {n} Gmail draft(s). Review them in Gmail, then send.")


if __name__ == "__main__":
    import json
    with open(os.path.join(ROOT, "config.json") if os.path.exists(os.path.join(ROOT, "config.json"))
              else os.path.join(ROOT, "config.example.json")) as f:
        draft_all(json.load(f))
