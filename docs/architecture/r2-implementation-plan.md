# R2 — Career Gap & Target Role Intelligence

**Release:** R2  
**Status:** Implementation kickoff / design baseline  
**Depends on:** R1 confirmed career profile and successful R1 acceptance gate

## 1. Goal

Answer: **Which target role am I aiming for, which requirements do I already demonstrate, what is missing, and why?**

R2 consumes the user-owned R1 profile. It must not re-run resume ingestion or treat unconfirmed extraction as authoritative.

## 2. First vertical slice

1. A signed-in user creates or updates a target role.
2. The user supplies a job description (pasted text initially; URL ingestion is deferred until source fetching and safety rules are defined).
3. The system extracts role requirements into normalized skill requirements.
4. Requirements are matched against the user's confirmed R1 skills and evidence.
5. The system persists a deterministic assessment with an explanation and source evidence.
6. The user can review and correct the assessment without changing their confirmed R1 profile.

## 3. Domain boundaries

- **TargetRole:** user-owned target title, optional seniority, location/work-mode preferences, and active state.
- **RoleSource:** user-provided job-description text, source label/URL when supplied, content hash, ingestion timestamp.
- **RoleRequirement:** normalized requirement text, canonical skill mapping when resolved, importance, minimum/optional status, and source position.
- **GapAssessment:** immutable assessment run tied to a target role, source revision, and R1 profile snapshot/version.
- **RequirementMatch:** one row per requirement with classification, deterministic score, matched R1 skill IDs, and explanation.

All user-owned rows must carry an owner relationship and every read/write must scope through the authenticated user. Do not accept a caller-supplied owner ID.

## 4. Matching contract

Initial classifications:

| Classification | Meaning |
|---|---|
| strong | Confirmed canonical skill match with supporting profile evidence |
| partial | Related skill or incomplete evidence supports part of the requirement |
| adjacent | Transferable/nearby skill exists, but the requirement is not directly demonstrated |
| missing | No matching or adjacent confirmed skill is found |
| unknown | Requirement could not be normalized or mapped with adequate confidence |

The initial assessment is deterministic and explainable. AI may assist requirement extraction and synonym suggestions, but it must not invent user skills or silently convert unconfirmed resume extraction into confirmed experience.

Each match records:
- requirement and canonical skill, if resolved;
- classification;
- deterministic score and scoring-rule version;
- matched user-skill IDs;
- evidence references from R1;
- human-readable rationale;
- whether the result needs user review.

## 5. Scoring principles

- Required requirements weigh more than preferred requirements.
- A strong match outranks partial, adjacent, missing, or unknown.
- Unknown is not silently treated as missing.
- Overall fit is a transparent weighted summary, not a hiring probability.
- The score must be reproducible from persisted inputs and a versioned rule set.
- Do not use protected or sensitive personal characteristics in scoring.

The exact numeric weights must be defined in code constants and tests before being exposed as a product promise. Keep the first release conservative and show the contributing requirements.

## 6. API contract (initial)

- `POST /r2/target-roles` — create target role.
- `GET /r2/target-roles` — list the current user's roles.
- `GET /r2/target-roles/{role_id}` — retrieve one owned role.
- `PATCH /r2/target-roles/{role_id}` — update role metadata.
- `POST /r2/target-roles/{role_id}/sources` — submit job-description text.
- `POST /r2/target-roles/{role_id}/assessments` — create assessment from the latest source and confirmed R1 profile.
- `GET /r2/assessments/{assessment_id}` — retrieve assessment and explanations.

All endpoints require authentication. Return 404 for resources outside the caller's ownership scope to avoid disclosing their existence.

## 7. Data and versioning

Persist the R1 profile version/snapshot hash, role-source content hash, extraction version, skill-taxonomy version, and scoring-rule version on each assessment. An assessment is historical evidence; a later profile or job-description edit creates a new assessment rather than rewriting old results.

Use PostgreSQL relational tables and existing Alembic workflow. Do not add pgvector solely because it appears in the roadmap. Decide on semantic retrieval only after an actual role-to-skill matching evaluation set demonstrates that exact/alias matching is insufficient.

## 8. R2 acceptance gates

- Target roles are isolated per user.
- Job descriptions are validated, size-limited, and stored with content hashes.
- Requirement extraction preserves source traceability.
- Canonical skill mapping is deterministic and versioned.
- Assessment uses confirmed R1 profile data only.
- Strong/partial/adjacent/missing/unknown behavior has unit and integration tests.
- Explanations identify the exact requirement and R1 evidence used.
- Unknown requirements remain visible for review.
- Re-running after profile/source changes creates a new assessment snapshot.
- No R2 workflow can mutate R1 confirmed profile data.
- API tests cover authentication, ownership, validation, empty profiles, and malformed descriptions.

## 9. Explicitly deferred

Market-wide job ingestion, job-board crawling, learning-resource ingestion, broad RAG, autonomous agents, vector infrastructure, Kafka, microservices, and Kubernetes belong to later releases unless measured requirements justify pulling them forward.

## 10. Dependency and release rule

R2 implementation can proceed behind its own branch, but it is not release-ready until R1 CI passes on a clean database and the complete local user journey (registration, login, PDF upload, worker extraction, profile correction, and explicit confirmation) is revalidated.
