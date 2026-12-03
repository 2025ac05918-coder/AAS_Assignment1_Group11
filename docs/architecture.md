# Architecture and pipeline report — Group 11

## 1 CONOPS
Employee reviews recommendations and raises corrections; reporting/hiring/PoC manager validates role and capacity; L&D partner curates catalogue; SME assesses task and signs off. AI drafts only: no automatic promotion, probation failure, disciplinary action or protected-attribute inference. Onboarding uses resume, interview, JD and Week-1 notes; promotion uses current/target JD, appraisals and 360; temporary assignment uses current stack, brief, KT and deadline. Batch for preparation and periodic sweeps; on-demand for new requests; schedule event for disruptions. Prototype CLI executes batch and default event; UI simulates on-demand/event. Human approval is a proposed workflow, not implemented authentication.

Targets (not measured production results): relevance >=80% SME-approved modules; rubric clarity >=90% assessor agreement; median skill lift >=1 level on 0–5 scale; p95 schedule update <2 seconds; gap in completion opportunity across shift/leave cohorts <5 percentage points after adjusting for role; 100% traceable plan versions. Measure with reviewer surveys, pre/post matched scores, event timestamps and cohort audits. Small synthetic sample cannot establish parity.

## 2 Data architecture
```mermaid
flowchart TD
 A[HR profiles / JD / feedback / briefs / KT] --> B[Bronze restricted raw]
 C[Catalogue and rubric] --> B
 D[HRMS shift / leave / calendar] --> B
 B --> Q{Quality gate}
 Q -->|fail| X[Quarantine / correction queue]
 Q -->|pass| S[Silver structured]
 S --> F[Unified features]
 S --> V[Document store / future vector index]
 F --> P[Draft plan + rubric]
 V --> P
 P --> O[OLTP versioned plans]
 D --> E[Schedule event]
 E --> O
 O --> W[OLAP metrics]
```
Production: immutable encrypted object storage for Bronze, schema-controlled Silver, columnar warehouse for OLAP, document/vector search with version filters, transactional OLTP. Prototype: local JSON and SQLite logical layers. Catalogue is indexed as documents by ID; embeddings and semantic search are not implemented. Resume/feedback/JD/brief text and source labels accompany manually structured synthetic skills. Production extraction uses schema-constrained parser with source spans and manager reconciliation; informal responsibilities are additive, never silently override official role requirements. Retry transient network failures with bounded exponential backoff (3 attempts), dead-letter persistent failures; local CLI has per-case error logging but no network connectors. Use source event IDs for idempotency and schema versions.

## 3 Quality and governance
Validate mandatory fields, JD version, skill ranges, missing capacity, feedback disagreement and email/phone-like PII; quarantine malformed cases and retain last approved plan pending correction. Prototype regex is limited; production DLP and named-entity detection needed. Bronze contains only synthetic input; real data must be encrypted and access-restricted. DPDP-oriented design: document lawful purpose and applicable basis, notices, minimisation, retention/deletion, correction/grievance handling, breach response and processor controls. HR/L&D may access restricted evidence by purpose; employees see own approved plans, managers see direct reports' relevant summaries, SMEs see rubric/task only, auditors see masked logs. Production SSO, row-level policy, encryption and audit access required; no claim of legal compliance or implemented RBAC.

## 4 Feature registry
| Feature | Source / formula |
|---|---|
| gaps | max(0, reconciled target minus current skill) |
| fitment | 1 minus sum gaps / sum target levels |
| feedback_severity | sum(5 minus observed feedback score) |
| unsaid_delta | positive increase beyond formal JD |
| promotion_gap | sum gaps for promotion track |
| stack_delta | sum gaps for PoC track |
| urgency_days | deadline minus as-of |
| capacity | weekly available hours |
Prerequisites from versioned catalogue graph. Same features() used for offline and online calculations; point-in-time cutoff rejects records observed or available after cutoff. Explicit allowlist avoids post-training outcomes. Store feature version, source hash, as-of and payload. Production bitemporal history and separate online retrieval API needed. Capacity and shift never affect skill gaps or promotion eligibility; only scheduling. Assess fairness through matched cohort completion and reviewer audits, not synthetic assertions.

## 5 Plan and schedule
Select modules matching positive gaps, recursively include prerequisites, reject cycles and missing coverage. Rule engine is explainable and deterministic; may recommend prerequisite refreshers even when skill already mastered. Rubric weights correctness 40, reproducibility 30, explanation 30; pass 75/100, designated SME reviewer, task specific to module. Reviewer sign-off remains manual. Weekly capacity allocation is sequential; two-week release crunch changes 6 to 1.5 hours, retaining order and recording before/after dates and parent hash. Dates are week buckets; modules sharing a week are ordered within it. No completed-module tracking; production needs effective-date events, completed work preservation and concurrency control. Deadline risk flagged for PoC. Run CLI for actual comparison evidence across three tracks.

## 6 Versioning and operations
Git versions code and source files; SHA-256 versions datasets, catalogue, features and plan snapshots. SQLite persists immutable-by-content snapshots and warehouse summaries. Restore a prior snapshot by hash after human review (no automated rollback UI). CLI orchestrates stages and logs pass/quarantine/errors and completion latency. Monitor missing feed, quarantine rate, gap distribution, catalogue/JD changes, schedule slippage and fairness; proposed triggers >5% quarantine, >20% relative gap-distribution change or >10% late modules prompt investigation. Revalidate and approve new rules before rollout; never automatically retrain on sensitive outcomes. Production event broker, retry/dead-letter queue, telemetry and alerting are design extensions.

## Trade-offs
Python/SQLite/JSON chosen for reproducibility, low cost and small bundle. Rules rather than LLM avoid API dependency and hallucination; manually structured evidence limits real-world coverage. No production scaling/security claims. Streamlit demonstrates workflow but is not a secure HR application.
