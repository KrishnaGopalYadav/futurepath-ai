# R1 Local Acceptance Runbook

This runbook validates the user journey against a local Docker Compose stack. Use a disposable test account and a non-sensitive sample PDF. Do not use a production resume for acceptance testing.

## 1. Start the stack

Ensure the local `.env` has the required PostgreSQL password and a non-default JWT/session secret. Then run:

```bash
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8000/health
docker compose logs --tail=100 worker
```

Confirm PostgreSQL, Redis, API, worker, and frontend are running. The API startup command applies Alembic migrations before serving requests.

## 2. Registration and login

In the frontend:
1. Register a new disposable account with a unique username and email.
2. Confirm the registration completes and the user is authenticated.
3. Sign out.
4. Sign in with the same account.
5. Reload the page and confirm the session remains valid.

Expected: registration returns a signed-in session; login resolves the same user; unauthenticated requests to protected R1 endpoints are rejected.

## 3. Resume upload and asynchronous extraction

1. Upload a valid text-based PDF resume through the UI.
2. Confirm the UI shows the new resume/processing job.
3. Wait for processing to reach `succeeded`.
4. Open the R1 career profile.

Expected: the worker completes the job and the profile shows extracted skills and any supported experience, education, projects, and certifications. Source-resume provenance should be available for extracted entities where present.

If processing fails, inspect `docker compose logs --tail=200 api worker` and the processing-job error fields before retrying.

## 4. User correction and confirmation

1. Edit a profile field (for example, the headline or professional summary).
2. Save the correction.
3. Reload the profile and verify the corrected value persisted.
4. Select **Confirm reviewed profile** in the career workspace.
5. Reload again and verify the confirmed state and timestamp remain present.
6. Edit and save a field after confirmation; verify the UI returns to the review-and-confirm state, then confirm again.

Expected: corrections persist in PostgreSQL and confirmation is explicit and durable.

## 5. Confirmed-profile protection

1. Record the current confirmed headline and at least one confirmed experience/skill.
2. Upload a second sample resume with deliberately different content.
3. Wait for its processing job to succeed.
4. Reload the profile.

Expected: the second resume creates new extraction evidence, but must not silently replace the previously confirmed profile data.

## 6. Isolation and cleanup

If a second disposable account is available, verify it cannot read the first account's resume, job, or profile resources. A cross-account resource lookup should return 404.

After acceptance, remove only the disposable test account/data using the project's supported cleanup procedure. Do not run `docker compose down -v` against a database containing data you want to keep; it deletes the Compose database and Redis volumes.

## Acceptance record

Record:
- Git commit SHA and date;
- registration/login result;
- resume upload ID and processing-job status;
- extraction counts by entity type;
- correction persistence result;
- confirmation persistence result;
- second-upload confirmed-profile protection result;
- account-isolation result;
- API/worker logs for any failures.

A passing GitHub Actions run validates the automated tests and clean-database service startup. It does not replace this browser-based local journey.
