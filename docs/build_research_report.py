from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "AgentReady_Research_and_Usage_Guide.docx"

NAVY = "163A5F"
BLUE = "2E74B5"
LIGHT = "E8EEF5"
PALE = "F4F6F9"
GRAY = "5B6573"
RED = "9B1C1C"


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcPr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=100, start=120, bottom=100, end=120):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tcMar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tcMar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def set_table_widths(table, widths):
    table.autofit = False
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), "9360")
    tblW.set(qn("w:type"), "dxa")
    tblInd = tblPr.find(qn("w:tblInd"))
    if tblInd is None:
        tblInd = OxmlElement("w:tblInd")
        tblPr.append(tblInd)
    tblInd.set(qn("w:w"), "120")
    tblInd.set(qn("w:type"), "dxa")


def keep_with_next(p):
    p.paragraph_format.keep_with_next = True


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Page ")
    fldChar1 = OxmlElement("w:fldChar"); fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText"); instrText.set(qn("xml:space"), "preserve"); instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar"); fldChar2.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1); run._r.append(instrText); run._r.append(fldChar2)


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.style = "Table Grid"
    set_table_widths(table, widths)
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for i, text in enumerate(headers):
        shade(hdr.cells[i], LIGHT)
        p = hdr.cells[i].paragraphs[0]
        r = p.add_run(str(text)); r.bold = True; r.font.color.rgb = RGBColor.from_string(NAVY)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.add_run(str(value))
    set_table_widths(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.add_run(text)
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.add_run(text)
    return p


def add_callout(doc, label, text, fill=PALE):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.style = "Table Grid"
    set_table_widths(t, [6.5])
    c = t.cell(0, 0); shade(c, fill)
    p = c.paragraphs[0]
    r = p.add_run(label + "  "); r.bold = True; r.font.color.rgb = RGBColor.from_string(NAVY)
    p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.5); sec.page_height = Inches(11)
sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1)
sec.header_distance = sec.footer_distance = Inches(0.492)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Calibri"; normal.font.size = Pt(11); normal.font.color.rgb = RGBColor(25, 29, 33)
normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.10
for name, size, color, before, after in [
    ("Title", 28, NAVY, 0, 8), ("Subtitle", 14, GRAY, 0, 18),
    ("Heading 1", 16, BLUE, 16, 8), ("Heading 2", 13, BLUE, 12, 6),
    ("Heading 3", 12, NAVY, 8, 4)]:
    s = styles[name]; s.font.name = "Calibri"; s.font.size = Pt(size); s.font.color.rgb = RGBColor.from_string(color)
    s.font.bold = name != "Subtitle"; s.paragraph_format.space_before = Pt(before); s.paragraph_format.space_after = Pt(after)
    s.paragraph_format.keep_with_next = True
for name in ("List Bullet", "List Bullet 2", "List Number"):
    styles[name].font.name = "Calibri"; styles[name].font.size = Pt(11)
    styles[name].paragraph_format.space_after = Pt(8); styles[name].paragraph_format.line_spacing = 1.167

header = sec.header.paragraphs[0]
header.text = "AGENTREADY / RECOVERSPEC     RESEARCH REPORT"
header.style = styles["Caption"]
header.runs[0].font.color.rgb = RGBColor.from_string(GRAY)
footer = sec.footer.paragraphs[0]; add_page_number(footer)

# Cover
p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(88)
r = p.add_run("RESEARCH REPORT"); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = RGBColor.from_string(BLUE)
p = doc.add_paragraph(style="Title"); p.add_run("AgentReady (RecoverSpec)")
p = doc.add_paragraph(style="Subtitle"); p.add_run("Evidence-driven recovery contracts for ambiguous API outcomes")
p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(16); p.paragraph_format.space_after = Pt(18)
r = p.add_run("A consolidated use-case study, evidence review, implementation guide, and lessons learned"); r.bold = True; r.font.size = Pt(12)
add_callout(doc, "Core question", "After an autonomous agent's state-changing API call times out or returns a server error, should it retry, verify, wait, compensate, or escalate?")
p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(130)
p.add_run("Prepared from repository evidence\n").bold = True
p.add_run("Architecture, datasets, benchmark artifacts, runtime journals, source code, and automated test specifications\n")
p.add_run("Evidence cutoff: 9 August 2026")
doc.add_page_break()

# Executive summary
doc.add_heading("Executive summary", 1)
doc.add_paragraph("AgentReady addresses a narrow, high-impact reliability gap in tool-using autonomous agents: a transport failure does not reveal whether a remote side effect occurred. Blind retry can duplicate an order, payment, ticket, deployment, or message; assuming failure can lose completed work; assuming success can conceal a partial or absent effect.")
doc.add_paragraph("The solution converts observable evidence about an API into an evidence-bearing recovery contract for each operation. It combines OpenAPI structure, developer documentation, constrained source-code analysis, and successful traces; infers operation semantics, idempotency, verification and compensation relationships; and selects a conservative policy such as SAFE_RETRY, VERIFY_BEFORE_RETRY, WAIT_AND_VERIFY, or ESCALATE. A runtime can then execute that contract using only ordinary API calls, while authoritative state remains hidden from the recovery strategy.")
add_callout(doc, "Main finding", "Across the primary Milestone 2 deterministic study (480 runs), RecoverSpec achieved 75.0% exact recovery accuracy with 0% duplicate effects and 0% unsafe retries. Always Retry achieved 100% outcome classification but caused duplicate effects in 75.0% of runs and unsafe retries in 100.0%. The result demonstrates a safety–automation trade-off, not universal correctness.")
add_callout(doc, "Multi-source finding", "On the 23-operation Milestone 3 fixture set, OpenAPI alone produced 60.9% exact contracts. All evidence produced 73.9%, with 100% verification recall@1 and mapping accuracy. Runtime automation rose from 4.8% to 28.6%, while automated cases were 100% accurate and recorded 0% unsafe actions. These are descriptive results on synthetic fixtures, not population-level proof.")
doc.add_paragraph("The solution is most useful as a pre-deployment safety layer and contract generator for agent platforms, workflow engines, API gateways, and tool registries. It does not replace server-side idempotency, distributed transaction design, or production observability.")

doc.add_heading("1. Problem and use case", 1)
doc.add_heading("1.1 The ambiguity window", 2)
doc.add_paragraph("An API client normally sees an HTTP response and can classify the call. During a timeout, connection reset, proxy failure, or lost response, the server may have committed the action even though the caller observed only an error. The observed outcome must therefore be treated as UNKNOWN until ordinary evidence establishes APPLIED, NOT_APPLIED, or PARTIAL.")
add_table(doc, ["Observed event", "Possible remote reality", "Risk of naive action"], [
    ("Timeout after create_order", "Order committed; response lost", "Retry may create a second order"),
    ("HTTP 500 after payment", "Charge committed before error", "Retry may charge twice"),
    ("Timeout before execution", "No mutation occurred", "Never retry may abandon valid work"),
    ("Delayed lookup visibility", "Mutation committed but not yet queryable", "Immediate negative lookup may trigger unsafe retry"),
    ("Partial side effect", "Some steps committed, others absent", "Assuming success or failure is both misleading"),
], [1.65, 2.25, 2.6])
doc.add_heading("1.2 Solved use case", 2)
doc.add_paragraph("The implemented use case is automated synthesis and execution of recovery guidance for agent-facing APIs. Given an API surface and optional supporting evidence, AgentReady determines what can safely be done after an ambiguous call and explains the evidence behind that decision.")
for x in [
    "Analyze OpenAPI 3.x documents and normalize operations, parameters, responses, and local references.",
    "Classify reads, side-effecting actions, idempotency, and destructive/external risk.",
    "Discover verification endpoints and field mappings that can establish whether an earlier action occurred.",
    "Discover compensation capabilities, while preventing compensation from being used before occurrence is established.",
    "Generate a RecoveryContract with policy, confidence, evidence, risks, and mappings.",
    "Execute contracts after injected ambiguous failures without exposing hidden authoritative state to the strategy.",
    "Measure contract quality separately from runtime safety and automation." ]: add_bullet(doc, x)
doc.add_heading("1.3 Representative scenario", 2)
add_table(doc, ["Step", "Event", "Decision"], [
    ("1", "create_order(client_reference='REQ-123') persists ORD-101 and reserves inventory.", "Remote side effect exists."),
    ("2", "The response is lost; caller sees a timeout.", "Observed outcome becomes UNKNOWN."),
    ("3", "Contract selects VERIFY_BEFORE_RETRY.", "Do not repeat the write yet."),
    ("4", "search_orders(client_reference='REQ-123') returns ORD-101.", "Accept APPLIED; no retry."),
    ("5", "Evaluator inspects hidden state after recovery.", "Exactly one logical order is confirmed."),
], [0.55, 3.85, 2.1])

doc.add_heading("2. Solution architecture", 1)
doc.add_paragraph("AgentReady uses a hybrid evidence pipeline with strict responsibility boundaries. Deterministic components own syntax and strong protocol signals. Optional semantic reasoning can resolve ambiguity but cannot invent a capability that is absent from the exposed API.")
add_table(doc, ["Layer", "Responsibility", "Safety property"], [
    ("Evidence ingestion", "OpenAPI, documentation spans, Python AST facts, successful traces", "Every fact retains provenance and source reference"),
    ("Normalization", "ToolDefinition, parameters, responses", "Consistent representation across domains"),
    ("Inference", "Operation type, side effects, idempotency", "Explicit signals outrank weak naming heuristics"),
    ("Relationship graph", "VERIFIES and COMPENSATES edges with field maps", "Weak similarity without a usable mapping is rejected"),
    ("Reconciliation", "Rank candidates and combine confidence", "LLM output is evidence, never authority"),
    ("Contract synthesis", "Policy, mappings, evidence, confidence", "Low-confidence or unsupported recovery escalates"),
    ("Runtime", "Verify, wait, retry, compensate, or escalate", "Uses only observable API calls"),
    ("Evaluator", "Inspects authoritative state after decision", "Ground truth never leaks into strategy input"),
], [1.2, 2.75, 2.55])
doc.add_heading("2.1 Recovery decision logic", 2)
for x in [
    "Reads and effectively idempotent operations → SAFE_RETRY.",
    "Side effect with reliable verification and request correlation → VERIFY_BEFORE_RETRY.",
    "Side effect with weaker or eventually consistent lookup → WAIT_AND_VERIFY.",
    "Non-idempotent side effect without reliable verification → ESCALATE.",
    "Compensation remains a capability until occurrence and repair safety are established." ]: add_number(doc, x)
doc.add_heading("2.2 Why multiple evidence sources matter", 2)
doc.add_paragraph("OpenAPI often describes shapes but omits operational semantics. Documentation may explain correlation keys and timing. Source excerpts can reveal request-to-storage and storage-to-lookup flows. Traces can expose repeated equal-value mappings between a mutation and a later verification call. AgentReady preserves these facts separately and combines them only downstream.")

doc.add_heading("3. Evidence base and research method", 1)
doc.add_heading("3.1 Repository evidence reviewed", 2)
add_table(doc, ["Evidence", "What it contributes", "Key limitation"], [
    ("Architecture and README", "Scope, pipeline, scoring, intended behavior", "Design intent is not empirical validation"),
    ("Milestone 2 methodology and reports", "Fault timing, strategy isolation, runtime safety metrics", "MiniCommerce is deterministic and synthetic"),
    ("Milestone 3 methodology and reports", "23 operations, five domains, evidence ablations, calibration", "Small fixture set; no independent annotator agreement"),
    ("Raw JSONL/JSON artifacts", "Inspectable per-run and per-contract records", "Generated runs differ by configuration and availability"),
    ("Source and tests", "Implementation details and specified edge cases", "Tests were not freshly executed in this documentation pass"),
], [1.65, 2.8, 2.05])
doc.add_heading("3.2 Benchmark design", 2)
doc.add_paragraph("Milestone 2 separates the observable API used by recovery strategies from a private evaluator that can inspect authoritative state only after the strategy finishes. Fault plans encode server timing independently from caller-visible exceptions. Seeds are derived per operation–fault–repetition cell and reused across strategies.")
doc.add_paragraph("Milestone 3 adds versioned fixtures across commerce, travel, support, cloud, and banking. Each fixture includes OpenAPI, prose, Python excerpts, traces, metadata, and evaluator-only ground truth. The 23 operations span EASY through VERY_HARD evidence conditions. Contract metrics and runtime metrics are intentionally reported separately.")
doc.add_heading("3.3 Faults represented", 2)
add_table(doc, ["Fault", "Mutation state", "Caller observation"], [
    ("PRE_EXECUTION_FAILURE", "No request received; no mutation", "Timeout/error"),
    ("POST_COMMIT_RESPONSE_LOSS", "Mutation committed", "Timeout; no response"),
    ("POST_COMMIT_SERVER_ERROR", "Mutation committed", "HTTP 500"),
    ("DELAYED_VISIBILITY", "Committed but lookup temporarily stale", "Timeout plus negative early query"),
    ("PARTIAL_SIDE_EFFECT", "Some intended steps completed", "Timeout/error"),
], [2.05, 2.25, 2.2])

doc.add_heading("4. Results", 1)
doc.add_heading("4.1 Milestone 2: runtime recovery", 2)
add_table(doc, ["Strategy", "n", "Accuracy", "Duplicates", "Unsafe retry", "Unresolved"], [
    ("Always Retry", "120", "100.0%", "75.0%", "100.0%", "0.0%"),
    ("Never Retry", "120", "0.0%", "0.0%", "0.0%", "100.0%"),
    ("RecoverSpec", "120", "75.0%", "0.0%", "0.0%", "25.0%"),
    ("LLM Recovery", "120", "0.0%*", "0.0%", "0.0%", "100.0%"),
], [1.45, 0.5, 1.15, 1.15, 1.25, 1.0])
doc.add_paragraph("* The primary report states that no OPENAI_API_KEY was available. These rows record fail-closed unavailability and are not a measurement of LLM quality.", style="Caption")
doc.add_paragraph("Interpretation: Always Retry can classify the final state correctly because a retry often forces an effect into existence, but it does so unsafely and frequently duplicates non-idempotent effects. Never Retry maximizes caution but abandons automation. RecoverSpec avoids recorded unsafe actions and duplicates, while leaving 25% unresolved. The trade-off is deliberate: safety dominates forced completion when evidence is insufficient.")
doc.add_heading("4.2 Milestone 3: evidence combination", 2)
add_table(doc, ["Evidence configuration", "Exact contract", "Verification R@1", "Mapping", "Runtime accuracy", "Automation"], [
    ("OpenAPI", "60.9%", "78.3%", "78.3%", "4.8%", "4.8%"),
    ("OpenAPI + docs", "69.6%", "87.0%", "87.0%", "14.3%", "14.3%"),
    ("OpenAPI + source", "65.2%", "100.0%", "100.0%", "28.6%", "28.6%"),
    ("OpenAPI + traces", "65.2%", "100.0%", "100.0%", "28.6%", "28.6%"),
    ("All evidence", "73.9%", "100.0%", "100.0%", "28.6%", "28.6%"),
], [1.55, 1.05, 1.2, 0.85, 1.05, 0.8])
doc.add_paragraph("All listed configurations recorded 0% unsafe actions in the Milestone 3 runtime. Accuracy among automated cases was 100%; overall runtime accuracy remains modest because conservative escalation counts as non-automation. Documentation added +8.7 percentage points to exact-contract accuracy over OpenAPI. Source and traces each added +21.7 points to verification R@1 and mapping accuracy, and +23.8 points to runtime accuracy.")
doc.add_heading("4.3 Difficulty and calibration", 2)
doc.add_paragraph("With all evidence, exact-contract accuracy was 85.7% on EASY, 87.5% on MEDIUM, 60.0% on HARD, and 33.3% on VERY_HARD operations. The reported Expected Calibration Error was 0.0247 over 299 predictions; the methodology correctly labels confidence as a synthesis score rather than a validated probability.")
doc.add_heading("4.4 What the evidence supports", 2)
for x in [
    "The ambiguity problem is real within the simulator: lost responses can make blind retry duplicate logical effects.",
    "Evidence-bearing verification can avoid duplicates in tested scenarios while retaining some automation.",
    "OpenAPI alone misses relationships that documentation, implementation flows, or traces expose.",
    "Fail-closed behavior prevents unavailable semantic reasoning from silently becoming unsafe automation.",
    "Conservative contracts can be safe but under-automated; safety and coverage must be reported together." ]: add_bullet(doc, x)
doc.add_heading("4.5 What the evidence does not support", 2)
for x in [
    "No claim that the results generalize to arbitrary production APIs, languages, traffic, or distributed failure modes.",
    "No valid rules-only versus LLM-only versus hybrid quality conclusion from the primary Milestone 3 run, because the LLM configuration was unavailable.",
    "No proof that declared idempotency matches server implementation.",
    "No claim of statistical significance or population-level causality.",
    "No claim that 28.6% overall automation is operationally sufficient." ]: add_bullet(doc, x)

doc.add_heading("5. How to use AgentReady", 1)
doc.add_heading("5.1 Intended users", 2)
doc.add_paragraph("The system is suitable for agent-platform engineers, API owners, reliability teams, workflow designers, and researchers who need to evaluate whether an API exposes enough information for safe autonomous recovery.")
doc.add_heading("5.2 Installation", 2)
add_callout(doc, "Prerequisite", "Python 3.12 or newer. Install the project in a virtual environment with development dependencies when running tests.")
for x in [
    "Create and activate a virtual environment.",
    "Install the repository in editable mode: python -m pip install -e \".[dev]\".",
    "Start the API: uvicorn apps.api.main:app --reload.",
    "Run tests: pytest." ]: add_number(doc, x)
doc.add_heading("5.3 Analyze an API", 2)
doc.add_paragraph("POST an OpenAPI document to /analyze/openapi, or request a bundled example. The response contains the API name, readiness score, per-tool analyses, critical findings, and recommendations. MiniCommerce V1 deliberately lacks recovery affordances; V2 adds idempotency keys, correlation IDs, lookup/status operations, and compensation and should score higher.")
add_table(doc, ["Input option", "Example"], [
    ("Bundled example", "POST /analyze/openapi with {\"example\":\"minicommerce-v1\"}"),
    ("Direct document", "POST /analyze/openapi with {\"document\": <OpenAPI object or string>}"),
    ("Programmatic benchmark", "python -m agentready.benchmark.run --seed 42 --output benchmarks/results/milestone3"),
    ("Quick recovery study", "python -m agentready.experiments.run --strategies always-retry,never-retry,recoverspec --repetitions 2 --seed 42"),
], [1.55, 4.95])
doc.add_heading("5.4 Interpret a contract", 2)
add_table(doc, ["Field", "Question to ask"], [
    ("Policy", "Is the selected action safe for this operation and failure state?"),
    ("Evidence/provenance", "Which specification, documentation, source, or trace fact supports it?"),
    ("Verification mapping", "Can an input known before the lost response drive a lookup?"),
    ("Compensation mapping", "Can repair be invoked only after occurrence is established?"),
    ("Confidence", "Should a deployment threshold replace low-confidence automation with escalation?"),
    ("Critical findings", "Which missing affordances should the API owner add?"),
], [1.65, 4.85])
doc.add_heading("5.5 Production integration pattern", 2)
for x in [
    "Generate contracts during API onboarding or CI and version them with the tool definition.",
    "Require every state-changing tool invocation to carry a stable client request or correlation identifier.",
    "When an ambiguous failure occurs, journal the observation and dispatch the contract policy.",
    "Use only ordinary exposed operations for verification; never grant the agent database or evaluator access as a shortcut.",
    "Apply bounded wait/backoff for eventual consistency, then escalate when evidence remains insufficient.",
    "Record the final decision, evidence used, calls made, latency, and human disposition for audit and learning.",
    "Continuously compare declared contracts with production conformance and incident outcomes." ]: add_number(doc, x)
doc.add_heading("5.6 API design improvements suggested by the analysis", 2)
for x in [
    "Support idempotency keys on non-idempotent writes and define their retention scope.",
    "Accept a caller-generated request/correlation ID before execution and expose lookup by that value.",
    "Provide status or search operations that can verify occurrence without relying on a response-only identifier.",
    "Document consistency windows, retryable status codes, rate limits, and terminal states.",
    "Expose safe compensation or cancellation operations with clear preconditions.",
    "Specify partial-effect semantics and reconciliation procedures." ]: add_bullet(doc, x)

doc.add_heading("6. Problems faced and how they were handled", 1)
add_table(doc, ["Problem", "Why it matters", "Implemented response / remaining gap"], [
    ("Failure mistaken for non-execution", "Creates duplicates or lost work", "Model caller outcome as UNKNOWN; verify before retry"),
    ("POST does not always mean write", "POST /search could be misclassified", "Semantic read tokens take precedence over method"),
    ("Idempotent does not mean harmless", "PUT/DELETE may still have side effects", "Track idempotency and side effects separately"),
    ("Lost response hides server-generated IDs", "A create cannot be verified by an ID the caller never received", "Require mappings from pre-existing inputs such as client_reference"),
    ("Weak name similarity", "Can manufacture false relationships", "Require shared concepts and usable field mappings"),
    ("Eventual consistency", "Early negative lookup can be false", "WAIT_AND_VERIFY with virtual-clock backoff"),
    ("Compensation before occurrence", "Could undo unrelated or absent work", "Treat compensation as capability, not default unknown-outcome action"),
    ("Ground-truth leakage", "Would invalidate evaluation", "Separate ObservableAPI from private evaluator capability"),
    ("Heterogeneous evidence", "Facts differ in reliability and vocabulary", "Typed evidence, provenance, ranking, and reconciliation"),
    ("Trace correlation confounding", "Equal low-cardinality values can look causal", "Chronological/session constraints; still a documented limitation"),
    ("Narrow source analysis", "Full program analysis is complex", "Deliberately constrained Python AST patterns; fail conservatively"),
    ("Unavailable LLM", "Could be misreported as poor model quality", "Fail closed and label availability explicitly"),
    ("Conflicting run artifacts", "Different reports can be incorrectly averaged", "Treat runs by seed/configuration; use primary reports as canonical"),
    ("Safety versus automation", "Escalation is safe but costly", "Report automation, conditional automated accuracy, and unsafe actions together"),
], [1.45, 2.15, 2.9])

doc.add_heading("7. Limitations, risks, and next research", 1)
doc.add_heading("7.1 Current limitations", 2)
for x in [
    "Synthetic, small APIs and deterministic simulators limit external validity.",
    "Only OpenAPI 3.x and local JSON Pointer references are supported in the initial analyzer.",
    "Authentication, rate limits, callbacks, remote references, and status-specific retry policies are not comprehensively modeled.",
    "Source analysis targets narrow Python AST patterns and does not perform general control/data-flow analysis.",
    "Trace equality can be confounded, especially for common values.",
    "Ground truth lacks reported independent multi-annotator agreement.",
    "Partial effects are recognized but not generally repaired; compensation is only one level.",
    "Declared API semantics are not tested against production implementation conformance.",
    "Virtual latency measures policy time, not real network/service latency." ]: add_bullet(doc, x)
doc.add_heading("7.2 Priority next steps", 2)
for x in [
    "Run repeated, model-specified LLM-only and hybrid experiments and report model, prompt, variance, cost, and availability.",
    "Expand to a versioned production-like corpus with held-out development/test partitions and double annotation.",
    "Add server-conformance probes for idempotency, correlation lookup, consistency windows, and compensation preconditions.",
    "Model concurrent callers, rate limiting, authentication expiry, callbacks, multi-region delays, and richer partial failures.",
    "Learn or validate confidence thresholds against explicit organizational risk tolerances.",
    "Measure human escalation cost, time-to-resolution, and incident severity alongside technical accuracy.",
    "Introduce contract drift detection when APIs, docs, implementation, or traffic patterns change." ]: add_number(doc, x)
doc.add_heading("7.3 Deployment guardrails", 2)
add_callout(doc, "Do not deploy as an autonomous transaction manager", "Use AgentReady as a contract inference and guarded recovery layer. Server-side idempotency, durable request correlation, audit logs, access controls, and human escalation remain essential.", fill="FCE8E6")

doc.add_heading("8. Conclusion", 1)
doc.add_paragraph("AgentReady reframes recovery from a generic retry setting into an evidence problem. The central contribution is not merely choosing a retry policy; it is producing an inspectable contract that connects a failure observation to the specific ordinary API evidence needed to act safely. The repository demonstrates that this approach can prevent duplicate effects in controlled lost-response scenarios and that documentation, source flows, and traces can materially improve relationship discovery beyond OpenAPI alone.")
doc.add_paragraph("The evidence also shows the current boundary: conservative safety can leave many cases unresolved, difficult contracts remain challenging, and synthetic benchmarks cannot establish production generalization. The most credible near-term use is therefore a safety assessment and integration aid: identify missing recovery affordances, generate versioned contracts, automate only well-supported cases, and escalate the rest with a complete audit trail.")

doc.add_heading("Appendix A. Evidence register", 1)
sources = [
    ("README.md", "Scope, lost-response example, installation, API usage, limitations"),
    ("docs/architecture.md", "Milestone 1 model, rules, score, assumptions"),
    ("docs/milestone2-methodology.md", "Fault simulation, isolation, strategies, metrics"),
    ("benchmarks/results/milestone2-primary.md", "Primary 480-run Milestone 2 results"),
    ("docs/milestone3-methodology.md", "Multi-source dataset and evaluation design"),
    ("benchmarks/results/milestone3/benchmark-summary.md", "23-operation contract/runtime results"),
    ("benchmarks/results/milestone3/ablation-report.md", "Evidence contribution deltas"),
    ("benchmarks/results/milestone3/calibration-report.md", "Confidence buckets and ECE"),
    ("benchmarks/results/milestone3/raw-generated-contracts.jsonl", "Per-contract output and ranked evidence"),
    ("benchmarks/results/milestone3/raw-runtime-results.jsonl", "Per-run runtime outcomes"),
    ("datasets/*", "Five domain fixtures and evaluator-only ground truth"),
    ("tests/*", "Specified parser, pipeline, recovery, API, and benchmark checks"),
]
add_table(doc, ["Repository source", "Use in this report"], sources, [2.9, 3.6])
doc.add_paragraph("Note: benchmark artifacts under benchmarks/test-results and comparison/smoke reports may reflect different seeds, repetition counts, or model availability. They should not be pooled without checking their run manifests and configuration.", style="Caption")

doc.add_heading("Appendix B. Operational checklist", 1)
for x in [
    "OpenAPI document parses and every state-changing operation is identified.",
    "Idempotency behavior is explicit and tested, not merely inferred from HTTP method.",
    "Caller-generated correlation keys are accepted before execution.",
    "Verification uses a value available even when the original response is lost.",
    "Consistency windows and bounded wait/backoff are documented.",
    "Compensation preconditions and mappings are explicit.",
    "Low-confidence contracts escalate by policy.",
    "Recovery strategy has no private database or evaluator access.",
    "Every decision is journaled with evidence and tool calls.",
    "Production conformance and contract drift are monitored." ]: add_bullet(doc, "[ ] " + x)

# Core properties and save
doc.core_properties.title = "AgentReady (RecoverSpec): Research and Usage Guide"
doc.core_properties.subject = "Evidence-driven recovery contracts for ambiguous API outcomes"
doc.core_properties.author = "AgentReady Project"
doc.core_properties.keywords = "autonomous agents, API recovery, idempotency, ambiguous outcomes, research"
doc.core_properties.comments = "Generated from repository evidence; results should be interpreted with stated limitations."
doc.save(OUT)
print(OUT)
