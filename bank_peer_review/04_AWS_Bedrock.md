# AWS Cloud & Bedrock — Banking/Finance Deep-Dive

**Status:** `[ ] Not started`  
**Banking Angle:** Data residency, VPC isolation, SOC2/PCI-DSS compliance, private model endpoints.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Your VPC                                  │
│                                                                   │
│  ┌──────────────┐    PrivateLink    ┌─────────────────────────┐  │
│  │  EKS / Lambda│ ───────────────► │  Bedrock VPC Endpoint   │  │
│  │  (Agent code)│                   │  (no public internet)   │  │
│  └──────┬───────┘                   └────────────┬────────────┘  │
│         │                                         │               │
│  ┌──────▼───────┐                   ┌────────────▼────────────┐  │
│  │  OpenSearch  │                   │  Amazon Bedrock          │  │
│  │  (Vector DB) │                   │  Claude / Titan / Llama  │  │
│  └──────┬───────┘                   └─────────────────────────┘  │
│         │                                                          │
│  ┌──────▼───────┐                                                  │
│  │  RDS Aurora  │                                                  │
│  │  (pgvector + │                                                  │
│  │   checkpoints│                                                  │
│  └──────────────┘                                                  │
└─────────────────────────────────────────────────────────────────┘
         │ CloudWatch Logs / CloudTrail (audit)
         ▼
    S3 (7-year log archival)
```

---

## 1. Bedrock Private Endpoints (VPC PrivateLink)

**Why it matters:** Without PrivateLink, Bedrock API calls traverse the public internet — a non-starter for banking.

### Terraform

```hcl
resource "aws_vpc_endpoint" "bedrock" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.us-east-1.bedrock-runtime"
  vpc_endpoint_type = "Interface"
  subnet_ids        = aws_subnet.private[*].id
  security_group_ids = [aws_security_group.bedrock_endpoint.id]
  private_dns_enabled = true
}

resource "aws_security_group" "bedrock_endpoint" {
  name   = "bedrock-endpoint-sg"
  vpc_id = aws_vpc.main.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.main.cidr_block]
  }
}
```

### Python — verify no public egress needed

```python
import boto3

# With PrivateLink + private_dns_enabled=True, this call never leaves VPC
bedrock = boto3.client(
    "bedrock-runtime",
    region_name="us-east-1",
    # No endpoint_url override needed when private DNS is enabled
)
```

---

## 2. Bedrock Guardrails (PII Redaction + Content Filtering)

**Use case:** Strip customer PII from LLM responses before they reach downstream systems or logs.

```python
import boto3
import json

bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")

# First: create the guardrail (one-time setup)
guardrails_client = boto3.client("bedrock", region_name="us-east-1")

guardrail = guardrails_client.create_guardrail(
    name="banking-pii-guardrail",
    description="Redact PII and block harmful content for banking AI",
    sensitiveInformationPolicyConfig={
        "piiEntitiesConfig": [
            {"type": "SSN", "action": "ANONYMIZE"},
            {"type": "CREDIT_DEBIT_CARD_NUMBER", "action": "ANONYMIZE"},
            {"type": "BANK_ACCOUNT_NUMBER", "action": "ANONYMIZE"},
            {"type": "EMAIL", "action": "ANONYMIZE"},
            {"type": "PHONE", "action": "ANONYMIZE"},
        ]
    },
    contentPolicyConfig={
        "filtersConfig": [
            {"type": "HATE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
            {"type": "VIOLENCE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
        ]
    },
    blockedInputMessaging="This input contains restricted content.",
    blockedOutputsMessaging="Output blocked by compliance policy.",
)

GUARDRAIL_ID = guardrail["guardrailId"]
GUARDRAIL_VERSION = "DRAFT"

# Use guardrail in every inference call
def invoke_with_guardrails(prompt: str, model_id: str = "anthropic.claude-sonnet-4-6") -> str:
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 4096,
        "messages": [{"role": "user", "content": prompt}],
    }
    response = bedrock.invoke_model(
        modelId=model_id,
        body=json.dumps(body),
        guardrailIdentifier=GUARDRAIL_ID,
        guardrailVersion=GUARDRAIL_VERSION,
        trace="ENABLED",
    )
    result = json.loads(response["body"].read())
    return result["content"][0]["text"]
```

---

## 3. Lambda + Step Functions for Event-Driven Agentic Workflows

**Use case:** Trigger fraud investigation pipeline when a transaction alert fires from Kinesis.

```python
# lambda_handler.py — entry point for each agent step
import json
import boto3
from typing import Any

bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")

def handler(event: dict[str, Any], context) -> dict:
    step = event["step"]
    state = event["state"]

    if step == "enrich_transaction":
        enriched = enrich_from_core_banking(state["transaction_id"])
        return {**state, "enriched_data": enriched, "next_step": "risk_score"}

    elif step == "risk_score":
        score = invoke_risk_model(state["enriched_data"])
        return {**state, "risk_score": score, "next_step": "decide"}

    elif step == "decide":
        if state["risk_score"] > 0.85:
            return {**state, "action": "block", "next_step": "notify_compliance"}
        return {**state, "action": "pass", "next_step": "END"}
```

```json
// step_functions_definition.json
{
  "Comment": "Fraud Investigation Pipeline",
  "StartAt": "EnrichTransaction",
  "States": {
    "EnrichTransaction": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:us-east-1:123456789:function:fraud-agent",
      "Parameters": { "step": "enrich_transaction", "state.$": "$" },
      "Next": "RiskScore"
    },
    "RiskScore": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:us-east-1:123456789:function:fraud-agent",
      "Parameters": { "step": "risk_score", "state.$": "$" },
      "Next": "Decide"
    },
    "Decide": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:us-east-1:123456789:function:fraud-agent",
      "Parameters": { "step": "decide", "state.$": "$" },
      "End": true
    }
  }
}
```

**Advantages for banking:**
- Full execution history in Step Functions console — auditable
- Each Lambda invocation is independently logged in CloudWatch
- Dead-letter queues (DLQ) for failed steps — no silent failures
- IAM role per Lambda — least-privilege access

---

## 4. EKS for Long-Running Agent Deployments

**Use case:** Persistent agent processes that maintain WebSocket connections, stream results, or run long credit analysis jobs.

### Deployment pattern

```yaml
# agent-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: credit-analysis-agent
  namespace: ai-agents
spec:
  replicas: 3
  selector:
    matchLabels:
      app: credit-analysis-agent
  template:
    metadata:
      labels:
        app: credit-analysis-agent
    spec:
      serviceAccountName: bedrock-agent-sa    # IRSA for Bedrock access
      containers:
        - name: agent
          image: 123456789.dkr.ecr.us-east-1.amazonaws.com/credit-agent:latest
          env:
            - name: AWS_REGION
              value: us-east-1
            - name: BEDROCK_GUARDRAIL_ID
              valueFrom:
                secretKeyRef:
                  name: bedrock-config
                  key: guardrail_id
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
---
# IRSA: allow pod to call Bedrock without static credentials
apiVersion: v1
kind: ServiceAccount
metadata:
  name: bedrock-agent-sa
  namespace: ai-agents
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789:role/bedrock-agent-role
```

### IAM policy for agents (least-privilege)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": [
        "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-sonnet-4-6",
        "arn:aws:bedrock:us-east-1::foundation-model/amazon.titan-embed-text-v1"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["logs:CreateLogGroup", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:123456789:log-group:/ai-agents/*"
    }
  ]
}
```

---

## 5. Bedrock Knowledge Bases vs. Self-Managed RAG

| | Bedrock Knowledge Bases | Self-Managed RAG |
|--|--|--|
| **Setup time** | Hours | Days–weeks |
| **Chunking control** | Limited (fixed/hierarchical) | Full control |
| **Hybrid search** | Not supported (dense only) | Full control |
| **Re-ranking** | Built-in (Cohere) | Pluggable |
| **Data residency** | Stays in your AWS account | Stays in your infra |
| **Custom embeddings** | Titan / Cohere only | Any model |
| **Cost** | Storage + retrieval fees | Infra cost |
| **Best for** | PoCs, standard doc Q&A | Production with custom chunking/hybrid search |

**Recommendation:** Start with Bedrock Knowledge Bases for PoC. Migrate to self-managed when you need hybrid search, custom chunkers, or clause-level retrieval.

---

## Compliance Checklist

| Control | Implementation |
|---------|----------------|
| Data residency | VPC PrivateLink — no public egress |
| Encryption at rest | S3/RDS/OpenSearch with KMS CMK |
| Encryption in transit | TLS 1.2+ enforced on all endpoints |
| Audit logging | CloudTrail + CloudWatch Logs + S3 archival |
| PII handling | Bedrock Guardrails + pre-embed redaction |
| Access control | IAM roles (IRSA for EKS), no static credentials |
| Least privilege | Per-agent IAM policies scoped to specific model ARNs |
| Incident response | DLQ on all async pipelines, CloudWatch alarms |

---

## Key Trade-offs

| Decision | Options | Banking Recommendation |
|----------|---------|----------------------|
| Compute | Lambda vs EKS | Lambda for event-driven steps; EKS for long-running agents |
| RAG hosting | Bedrock KB vs self-managed | Self-managed for production; Bedrock KB for PoC |
| Model access | Public endpoint vs PrivateLink | Always PrivateLink in banking |
| Credentials | Static keys vs IRSA | Always IRSA — no static credentials |
| Orchestration | Lambda + Step Functions vs EKS + LangGraph | Step Functions for simple pipelines; LangGraph on EKS for complex agents |

---

## Next Steps

- [ ] Set up VPC PrivateLink for Bedrock in your AWS account
- [ ] Create Bedrock Guardrail with PII entity redaction configured
- [ ] Configure IRSA for EKS pods (no static AWS credentials in containers)
- [ ] Define Step Functions state machine for your primary agentic workflow
- [ ] Set up CloudWatch Log Groups + S3 archival for 7-year audit retention
- [ ] Run `aws bedrock list-foundation-models` to confirm available models in your region

---

**Back to:** [README.md](README.md)
