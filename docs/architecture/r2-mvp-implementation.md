# R2 Target Role & Gap Intelligence — MVP Implementation Notes

## Delivered vertical slice (initial)

- Authenticated target-role create/list/read/update endpoints.
- User-owned job-description text submission with a 20,000-character bound, SHA-256 source hash, source label and optional URL metadata.
- Deterministic requirement extraction from bullets, numbered lines, or plain text.
- Versioned starter skill aliases; requirements that cannot be mapped remain explicitly `unknown`.
- Gap assessment requires an explicitly confirmed R1 profile and uses only confirmed R1 skills.
- Classifications: `strong`, `partial`, `adjacent`, `missing`, `unknown`.
- Required requirements have twice the weight of preferred requirements.
- Unknown requirements are excluded from the known-skill fit denominator and counted separately; if no known requirements exist, overall score is null.
- Assessments persist the exact source-content hash, full confirmed-profile snapshot hash, scoring version, requirement matches and explanations. Later assessments are new immutable records.
- Every R2 resource query is scoped by the authenticated user; cross-user lookups return 404.

## API

- `POST /r2/target-roles`
- `GET /r2/target-roles`
- `GET /r2/target-roles/{role_id}`
- `PATCH /r2/target-roles/{role_id}`
- `POST /r2/target-roles/{role_id}/sources`
- `POST /r2/target-roles/{role_id}/assessments`
- `GET /r2/assessments/{assessment_id}`

A source submission uses JSON with `source_text`, optional `source_label`, and optional `source_url`. The URL is stored as metadata only; this MVP does not fetch remote pages.

## Deliberate MVP limits

The starter skill taxonomy is deliberately small and deterministic. It is not a complete labour-market taxonomy, and it does not claim hiring probability. Unmapped requirements remain visible rather than being inferred. AI extraction, job-board crawling, vector retrieval, learning recommendations, and market intelligence remain future work.

## Release gates still required

- R1 acceptance CI must pass before R2 is merged to main.
- R2 needs a clean-database migration test, API integration tests for authentication and ownership, and assessment persistence tests.
- Add a UI workflow before describing R2 as end-user complete.

## User-facing workflow

The authenticated `/target-roles` workspace is linked from the R1 career workspace. It supports:
1. Create a target role and choose seniority.
2. Select an existing target role.
3. Paste a job description (maximum 20,000 characters) and optionally label its source.
4. Review extracted skill requirements and unmapped requirements.
5. Run an assessment against the explicitly confirmed R1 profile.
6. Review the overall known-requirement score, per-requirement classification, and rationale.

The UI does not fetch a URL or claim to provide a hiring probability. It displays the scoring-rule version and makes the unknown-requirement exclusion explicit.
