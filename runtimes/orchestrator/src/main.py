# Minimal AgentCore orchestrator example — calls Bedrock via the Converse
# API on each /invocations request and returns the model's reply.
#
# Replace the system prompt and add tool wiring (Knowledge / Diagnostics /
# Escalation) as the real orchestrator grows. Memory + Gateway integration
# is handled by the AgentCore Runtime itself; the runtime ARN this image is
# attached to is configured by the IaC repo (layers/ai/agentcore.tf).

import os

import boto3
from bedrock_agentcore.runtime import BedrockAgentCoreApp

REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-6")

bedrock = boto3.client("bedrock-runtime", region_name=REGION)
app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context):
    user_message = (payload or {}).get("prompt") or (payload or {}).get("message") or ""
    if not user_message:
        return {"error": "payload missing 'prompt' or 'message' field"}

    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": user_message}]}],
        inferenceConfig={"maxTokens": 1024, "temperature": 0.3},
    )
    reply = response["output"]["message"]["content"][0]["text"]
    return {"reply": reply, "model": MODEL_ID}


if __name__ == "__main__":
    app.run()
