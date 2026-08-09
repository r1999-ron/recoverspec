# RecoverSpec

### Evidence-Driven Recovery Contracts for Autonomous AI Agents

> **Package:** `agentready`

RecoverSpec is a reliability framework for autonomous AI agents that interact with **state-changing APIs**.

It addresses a deceptively difficult question:

> After a tool call times out, loses its response, or returns an ambiguous server error, should the agent **retry, verify, wait, compensate, or escalate**?

A timeout does not necessarily mean that the remote operation failed.

An order may have been created.
A payment may already have been charged.
A deployment may already be running.
A support ticket may already exist.

Blindly retrying these operations can create duplicate or unsafe real-world side effects.

RecoverSpec analyzes the evidence available around an API and generates an **evidence-backed recovery contract** that tells the agent runtime how an ambiguous tool invocation should be handled.

---

# Why this problem exists

Consider an autonomous agent calling:

```text
create_order(client_reference="REQ-123")
```

The server performs the operation:

```text
Order ORD-101 created
Inventory reserved
Transaction committed
```

but the response is lost.

The agent sees only:

```text
TimeoutError
```

The actual situation is therefore:

```text
Observed outcome: UNKNOWN

Possible remote state:

1. Request never executed
2. Request executed successfully
3. Request partially executed
4. Request executed but verification is temporarily stale
```

A naive retry policy may do this:

```text
create_order("REQ-123")
        ↓
     TIMEOUT
        ↓
      RETRY
        ↓
create_order("REQ-123")
        ↓
     ORD-102
```

Now two logical orders may exist.

RecoverSpec instead asks:

> What observable API evidence can establish whether the original operation occurred?

---

# The Core Idea

RecoverSpec converts information about an API into a versioned **RecoveryContract**.

Evidence can come from:

```text
OpenAPI specifications
        +
API documentation
        +
source-code signals
        +
successful execution traces
```

The system analyzes this evidence to determine:

* whether an operation is a read or state-changing action
* whether the operation is effectively idempotent
* whether retrying may create duplicate side effects
* whether another API operation can verify the original outcome
* which request fields can be used to perform that verification
* whether eventual consistency requires waiting before verification
* whether a compensation operation exists
* how strong the supporting evidence is

The resulting recovery policy can be:

```text
SAFE_RETRY

VERIFY_BEFORE_RETRY

WAIT_AND_VERIFY

ESCALATE
```

Compensation is treated as a guarded capability rather than an automatic response to an unknown outcome.

---

# Where RecoverSpec Fits

RecoverSpec sits in the **tool execution / reliability layer** between an agent orchestrator and external APIs.

```text
┌──────────────────────────────┐
│             LLM              │
└───────────────┬──────────────┘
                │
                ▼
┌──────────────────────────────┐
│      Agent Orchestrator      │
│                              │
│ LangGraph / LangChain /      │
│ custom agent runtime         │
└───────────────┬──────────────┘
                │
                ▼
┌──────────────────────────────┐
│    Tool Execution Layer      │
│                              │
│ Authentication               │
│ Rate limiting                │
│ Observability                │
│ Circuit breaking             │
│                              │
│ ★ RecoverSpec                │
│                              │
│ Recovery / retry control     │
└───────────────┬──────────────┘
                │
                ▼
┌──────────────────────────────┐
│        External APIs         │
└──────────────────────────────┘
```

RecoverSpec does **not** replace the agent planner.

It controls what happens when an already-selected state-changing tool encounters an ambiguous execution outcome.

---

# Example Integration

Suppose an agent exposes:

```python
@tool
def create_order(
    customer_id: str,
    client_reference: str
):
    ...
```

Instead of blindly retrying:

```python
try:
    return create_order(**args)

except TimeoutError:
    return create_order(**args)
```

the execution layer can delegate ambiguous failures to RecoverSpec:

```python
try:
    return execute_tool(tool_name, arguments)

except AmbiguousFailure as failure:
    return recovery_runtime.recover(
        operation=tool_name,
        arguments=arguments,
        failure=failure,
    )
```

RecoverSpec loads the contract for the operation:

```yaml
operation: create_order

policy: VERIFY_BEFORE_RETRY

verification:
  operation: search_orders

  mappings:
    client_reference:
      from_request: client_reference

confidence: 0.94
```

and executes:

```text
create_order("REQ-123")
        ↓
     TIMEOUT
        ↓
VERIFY_BEFORE_RETRY
        ↓
search_orders(
    client_reference="REQ-123"
)
        ↓
    ORD-101 found
        ↓
Original call = APPLIED
        ↓
     NO RETRY
```

The important property is that verification uses information available **before the lost response**.

A server-generated identifier returned only in the lost response cannot safely be relied upon for recovery.

---

# Two-Phase Design

RecoverSpec separates **contract generation** from **runtime recovery**.

## Phase 1 — API Analysis

Usually performed during:

```text
API onboarding
CI/CD
tool registration
agent deployment
```

Pipeline:

```text
OpenAPI
   │
Documentation
   │
Source signals
   │
Execution traces
   │
   ▼
Evidence ingestion
   │
   ▼
Normalization
   │
   ▼
Operation semantics
   │
   ▼
Relationship discovery
   │
   ├── VERIFIES
   │
   └── COMPENSATES
   │
   ▼
Evidence reconciliation
   │
   ▼
RecoveryContract
```

Contracts can then be versioned alongside the agent's tool definitions.

---

## Phase 2 — Runtime Recovery

When the agent calls a tool:

```text
Agent
  ↓
Tool call
  ↓
External API
```

A successful call simply returns normally.

An ambiguous failure triggers:

```text
Timeout / Reset / Ambiguous 5xx
              ↓
      RecoverSpec Runtime
              ↓
       Load contract
              ↓
        Select policy
              ↓
 ┌────────────┼─────────────┐
 ↓            ↓             ↓
Retry       Verify         Wait
                             ↓
                          Verify
              │
              ▼
          Resolved?
          /       \
        yes       no
         ↓         ↓
      return    escalate
      result
```

The LLM does not need to improvise recovery behavior.

---

# Evidence Model

RecoverSpec uses multiple evidence sources because OpenAPI alone often describes API structure without describing enough operational semantics.

### OpenAPI

Useful for:

```text
HTTP method
parameters
request schemas
response schemas
operation identifiers
protocol-level idempotency signals
```

### Documentation

Can reveal:

```text
correlation identifiers
idempotency-key semantics
eventual consistency windows
retry guidance
lookup behavior
terminal states
```

### Source-Code Signals

Constrained static analysis can expose relationships such as:

```text
request.client_reference
        ↓
database.order.external_reference
```

or:

```text
create_order.request_id
        ↓
search_order.request_id
```

### Execution Traces

Successful traces can provide evidence that fields from one operation are later reused by another operation capable of verification.

---

# LLM Safety Boundary

RecoverSpec uses a hybrid architecture.

Strong structural and protocol signals remain deterministic.

Optional LLM reasoning is used for semantic ambiguity, but:

> **LLM output is evidence, not authority.**

The model cannot invent:

* an endpoint that does not exist
* a verification identifier unavailable to the caller
* a compensation capability not exposed by the API
* a safe retry policy unsupported by evidence

Weak or conflicting evidence causes the system to fail conservatively.

```text
Insufficient evidence
        ↓
     ESCALATE
```

rather than:

```text
Insufficient evidence
        ↓
   LLM guesses
        ↓
State-changing operation
```

---

# Lost-Response Example

```text
create_order(client_reference="REQ-123")

        │
        ▼

Server persists ORD-101
and reserves inventory

        │
        ▼

Response is lost

        │
        ▼

Caller sees TIMEOUT

        │
        ▼

Observed state = UNKNOWN

        │
        ▼

RecoveryContract:
VERIFY_BEFORE_RETRY

        │
        ▼

search_orders(
  client_reference="REQ-123"
)

        │
        ▼

ORD-101 found

        │
        ▼

Outcome = APPLIED

        │
        ▼

Do not repeat create_order()
```

Under the same non-idempotent lost-response scenario, an `ALWAYS_RETRY` strategy may issue the mutation again and create another logical side effect.

---

# Evaluation

RecoverSpec is evaluated using deterministic fault injection while maintaining a strict separation between:

```text
Recovery strategy
       │
       ▼
Observable API
```

and:

```text
Private evaluator
       │
       ▼
Authoritative state
```

The recovery algorithm never receives direct access to hidden ground truth.

## Milestone 2 — Runtime Recovery

The primary deterministic study contained **480 runs** across four recovery strategies.

For RecoverSpec:

```text
Exact recovery accuracy      75%
Duplicate side effects        0%
Unsafe retries                0%
Unresolved outcomes          25%
```

The `Always Retry` baseline achieved 100% final-state classification but produced:

```text
Duplicate side effects       75%
Unsafe retries              100%
```

The experiment therefore demonstrates a **safety–automation trade-off**.

RecoverSpec intentionally leaves some cases unresolved rather than forcing an action when evidence is insufficient.

---

# Milestone 3 — Multi-Source Contract Synthesis

A separate benchmark evaluates recovery-contract generation across **23 operations** spanning:

```text
Commerce
Banking
Travel
Cloud
Support
```

Using all available evidence:

```text
Exact contract accuracy            73.9%
Verification recall@1             100.0%
Verification mapping accuracy     100.0%
Runtime automation                 28.6%
Accuracy among automated cases    100.0%
Unsafe actions recorded             0.0%
```

OpenAPI alone achieved **60.9% exact-contract accuracy**, while combining all evidence increased it to **73.9%**.

These experiments use controlled synthetic fixtures and are not claims of universal production performance.

---

# Failure Models

The benchmark models several ambiguous failure classes.

### Pre-execution failure

```text
Request never reaches execution
        ↓
No mutation
        ↓
Caller sees timeout/error
```

### Post-commit response loss

```text
Mutation committed
        ↓
Response lost
        ↓
Caller sees timeout
```

### Post-commit server error

```text
Mutation committed
        ↓
Server returns HTTP 500
```

### Delayed visibility

```text
Mutation committed
        ↓
Verification endpoint temporarily stale
        ↓
Immediate lookup returns negative
```

### Partial side effect

```text
Some intended steps succeed
        ↓
Others do not
        ↓
Caller receives ambiguous failure
```

---

# Installation

Python **3.12+** is required.

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows
.venv\Scripts\activate

python -m pip install -e ".[dev]"
```

Start the API:

```bash
uvicorn apps.api.main:app --reload
```

---

# Analyze an API

Analyze the bundled MiniCommerce example:

```bash
curl -X POST http://127.0.0.1:8000/analyze/openapi \
  -H "content-type: application/json" \
  -d '{"example":"minicommerce-v1"}'
```

Or provide an OpenAPI document directly:

```json
{
  "document": {
    "openapi": "3.1.0",
    "info": {
      "title": "Example API",
      "version": "1"
    },
    "paths": {}
  }
}
```

The analyzer returns:

```text
api_name

agent_readiness_score

tool_analyses

critical_findings

recommendations
```

MiniCommerce V1 intentionally lacks several recovery affordances.

MiniCommerce V2 introduces capabilities such as:

```text
idempotency keys
caller-generated request IDs
lookup/status operations
compensation operations
```

and should therefore receive a stronger readiness assessment.

---

# Run the Runtime Benchmark

No model API key is required for the deterministic strategies.

```bash
python -m agentready.experiments.run \
  --strategies always-retry,never-retry,recoverspec \
  --repetitions 2 \
  --seed 42
```

To include the LLM baseline:

```bash
python -m agentready.experiments.run \
  --strategies always-retry,never-retry,recoverspec,llm \
  --repetitions 2 \
  --seed 42
```

If the required model configuration is unavailable, the LLM strategy fails closed while the deterministic strategies continue.

Results and execution journals are written under:

```text
benchmarks/results/
```

---

# Run the Multi-Source Benchmark

```bash
python -m agentready.benchmark.run \
  --seed 42 \
  --output benchmarks/results/milestone3
```

The benchmark produces:

```text
raw generated contracts

raw runtime results

benchmark summary

evidence ablation report

confidence calibration report
```

and evaluates:

```text
OpenAPI-only analysis

documentation evidence

source evidence

trace evidence

all-evidence synthesis

difficulty buckets

confidence calibration

low-confidence escalation
```

---

# Testing

Run:

```bash
pytest
```

Tests cover:

* OpenAPI parsing and local references
* read/write classification
* idempotency inference
* verification relationship discovery
* request-field mappings
* compensation relationships
* evidence provenance
* risk analysis
* scoring
* runtime recovery
* API endpoints
* POST-based search endpoints
* PUT and DELETE semantics
* ambiguous outcomes
* benchmark isolation

---

# What RecoverSpec Is Not

RecoverSpec is **not**:

```text
a distributed transaction manager

a replacement for server-side idempotency

a replacement for Saga orchestration

a generic HTTP retry library

an LLM deciding whether requests should be repeated

a production database consistency oracle
```

It is best understood as:

> **A contract-inference and guarded recovery layer for state-changing agent tool calls.**

---

# Where It Can Be Used

RecoverSpec can be integrated into agent platforms that allow autonomous systems to perform real-world mutations.

Examples include:

### Commerce Agents

```text
create_order
cancel_order
reserve_inventory
issue_refund
```

### Financial / Payment Workflows

```text
initiate_payment
transfer_funds
create_invoice
refund_payment
```

### Cloud Infrastructure Agents

```text
create_vm
deploy_service
restart_cluster
provision_database
delete_resource
```

### Travel Agents

```text
create_booking
cancel_booking
reserve_room
change_itinerary
```

### Support Automation

```text
create_ticket
close_ticket
issue_credit
change_subscription
```

### Enterprise Workflow Agents

```text
create_purchase_order
approve_request
modify_account
trigger_workflow
send_external_message
```

RecoverSpec becomes especially relevant whenever:

```text
tool call
   +
real side effect
   +
possible ambiguous failure
   =
risk of unsafe retry
```

---

# Deployment Pattern

A production-oriented integration would typically generate contracts during:

```text
API onboarding
        ↓
tool registration
        ↓
CI / deployment
```

and version them alongside the tool definition.

At runtime:

```text
Agent invokes state-changing tool
              ↓
       request journaled
              ↓
      external API called
              ↓
      ambiguous failure?
          /          \
        no           yes
        ↓             ↓
   normal result   load contract
                      ↓
              execute recovery
                      ↓
           verify / retry / wait
                      ↓
              resolved?
               /     \
             yes     no
              ↓       ↓
           return   escalate
```

Stable caller-generated correlation identifiers should be attached to state-changing tool calls whenever the downstream API supports them.

---

# Current Limitations

RecoverSpec is currently a research prototype.

Important limitations include:

* synthetic and relatively small benchmark APIs
* OpenAPI 3.x with local JSON Pointer support in the initial analyzer
* constrained Python AST analysis rather than general program analysis
* incomplete modeling of authentication and rate limiting
* incomplete callback and asynchronous workflow modeling
* limited partial-effect repair
* no general validation that declared API semantics match production implementations
* possible confounding in trace-based field correlation
* no claim of population-level statistical generalization

The benchmark results should therefore be interpreted as controlled evidence about the proposed recovery mechanism rather than production guarantees.

---

# Roadmap

Future research directions include:

* production-like API corpus
* held-out benchmark datasets
* independent annotation
* deterministic vs LLM-only vs hybrid comparison
* server-side idempotency conformance testing
* contract drift detection
* concurrent caller simulation
* authentication-expiry recovery
* rate-limit-aware policies
* multi-region delays
* richer partial-effect modeling
* human escalation cost measurement
* confidence threshold calibration

---

# Research Goal

RecoverSpec reframes agent recovery from:

> **"Should this HTTP error be retried?"**

into:

> **"What evidence tells us what actually happened, and what is the safest action we can take next?"**

The long-term goal is to make existing APIs safer for autonomous agents without requiring every API provider to redesign its entire interface specifically for AI agents.

---

## License

Apache-2.0
