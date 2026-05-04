# hubspot-ticket — AgentCore Gateway target for the Escalation capability.
# Reads the HubSpot private-app token from Secrets Manager via the AWS
# Parameters and Secrets Lambda Extension (localhost:2773), then creates a
# CRM ticket via HubSpot REST v3.
#
# Invoked by AgentCore Gateway with the inline tool schema declared in
# layers/ai/agentcore.tf — fields: summary, session_id, priority.


import json
import os
import urllib.error
import urllib.request

EXTENSION_PORT = 2773
SECRET_NAME = os.environ["HUBSPOT_API_KEY_SECRET_NAME"]
HUBSPOT_TICKETS_URL = "https://api.hubapi.com/crm/v3/objects/tickets"

# Default HubSpot pipeline + stage IDs. "0" / "1" are the out-of-the-box
# Support pipeline; override per-account if you've customised pipelines.
PIPELINE_ID = os.environ.get("HUBSPOT_PIPELINE_ID", "0")
PIPELINE_STAGE_ID = os.environ.get("HUBSPOT_PIPELINE_STAGE_ID", "1")


def _get_token() -> str:
    url = f"http://localhost:{EXTENSION_PORT}/secretsmanager/get?secretId={SECRET_NAME}"
    req = urllib.request.Request(
        url,
        headers={"X-Aws-Parameters-Secrets-Token": os.environ.get("AWS_SESSION_TOKEN", "")},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        body = json.loads(resp.read())
    return body["SecretString"]


def _coerce_payload(event: dict) -> dict:
    # AgentCore Gateway sends the tool args either at the top level or
    # nested under "input" / "arguments" depending on schema type. Handle
    # both so the same code works during local invokes and via Gateway.
    for key in ("input", "arguments", "parameters"):
        if isinstance(event.get(key), dict):
            return event[key]
    return event


def lambda_handler(event, context):
    args = _coerce_payload(event if isinstance(event, dict) else json.loads(event))
    summary = args.get("summary", "").strip()
    session_id = args.get("session_id", "").strip()
    priority = args.get("priority", "MEDIUM").upper()

    if not summary or not session_id:
        return {"statusCode": 400, "body": json.dumps({"error": "summary and session_id required"})}

    try:
        token = _get_token()
    except Exception as exc:
        return {"statusCode": 500, "body": json.dumps({"error": f"secret fetch failed: {exc}"})}

    body = {
        "properties": {
            "subject": f"Ryvid chat handoff — {summary}"[:255],
            "content": f"Session {session_id}\n\n{summary}",
            "hs_pipeline": PIPELINE_ID,
            "hs_pipeline_stage": PIPELINE_STAGE_ID,
            "hs_ticket_priority": priority if priority in ("LOW", "MEDIUM", "HIGH") else "MEDIUM",
        }
    }

    req = urllib.request.Request(
        HUBSPOT_TICKETS_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return {"statusCode": exc.code, "body": json.dumps({"error": exc.read().decode()})}
    except Exception as exc:
        return {"statusCode": 502, "body": json.dumps({"error": f"hubspot call failed: {exc}"})}

    return {
        "statusCode": 200,
        "body": json.dumps({"ticket_id": result.get("id"), "session_id": session_id}),
    }
