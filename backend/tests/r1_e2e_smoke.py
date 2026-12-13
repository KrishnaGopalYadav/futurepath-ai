"""End-to-end R1 acceptance smoke test for a fresh CI Compose stack."""
import time

import httpx


BASE_URL = "http://127.0.0.1:8000"
USERNAME = "ci_r1_acceptance"
EMAIL = "ci-r1-acceptance@example.com"
PASSWORD = "Strong-CI-Password-2026"


def make_pdf(lines: list[str]) -> bytes:
    """Create a minimal one-page, text-based PDF without external tooling."""
    def escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    commands = ["BT", "/F1 10 Tf", "50 780 Td", "14 TL"]
    for index, line in enumerate(lines):
        if index:
            commands.append("T*")
        commands.append(f"({escape(line)}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("ascii", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode())
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(output)


def resume_lines(name: str, role: str, company: str, skill: str) -> list[str]:
    return [
        f"{name} | {role}",
        "PROFESSIONAL SUMMARY",
        f"Experienced {role} with practical delivery experience in {skill}.",
        "TECHNICAL SKILLS",
        f"Tools: {skill}, Python, SQL",
        "PROFESSIONAL EXPERIENCE",
        f"{role} - {company} | Remote Jan 2020 - Present",
        "Delivered measurable improvements and collaborated with cross-functional teams.",
        "EDUCATION",
        "BTech | Example Institute 2015-2019",
        "PROJECTS",
        "Quality Automation Platform | Python",
        "Built a repeatable automated testing workflow.",
        "CERTIFICATIONS",
        "Certified Quality Practitioner",
    ]


def wait_for_job(client: httpx.Client, resume_id: str) -> dict:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        response = client.get(f"/resumes/{resume_id}/processing-job")
        response.raise_for_status()
        job = response.json()
        if job and job["status"] in {"succeeded", "failed"}:
            assert job["status"] == "succeeded", job
            return job
        time.sleep(1)
    raise AssertionError(f"Resume processing timed out: {resume_id}")


def upload_resume(client: httpx.Client, lines: list[str]) -> str:
    response = client.post(
        "/resumes",
        files={"file": ("acceptance-resume.pdf", make_pdf(lines), "application/pdf")},
    )
    assert response.status_code == 202, response.text
    resume_id = response.json()["id"]
    wait_for_job(client, resume_id)
    return resume_id


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=20, follow_redirects=True) as client:
        health = client.get("/health")
        health.raise_for_status()

        anonymous = httpx.Client(base_url=BASE_URL, timeout=20)
        try:
            assert anonymous.get("/r2/target-roles").status_code in {401, 403}
        finally:
            anonymous.close()

        registered = client.post(
            "/auth/register",
            json={"username": USERNAME, "email": EMAIL, "password": PASSWORD},
        )
        assert registered.status_code == 201, registered.text
        user_id = registered.json()["id"]

        # Exercise a real sign-out/sign-in round trip, not only the registration cookie.
        logged_out = client.post("/auth/logout")
        logged_out.raise_for_status()
        login = client.post(
            "/auth/login",
            data={"username": USERNAME, "password": PASSWORD},
        )
        assert login.status_code == 200, login.text
        assert login.json()["user"]["id"] == user_id

        first_resume = upload_resume(
            client,
            resume_lines("Candidate One", "QA Engineer", "Example Systems", "Selenium"),
        )
        profile = client.get("/r1/career-profile")
        profile.raise_for_status()
        first_profile = profile.json()
        assert first_profile["profile"], first_profile
        assert first_profile["experiences"], first_profile
        assert first_profile["education"], first_profile
        assert first_profile["skills"], first_profile

        # The workspace's profile form sends only the profile section; other extracted
        # sections must remain intact when the user edits a headline or summary.
        partial_save = client.put(
            "/r1/career-profile",
            json={"profile": {"headline": "Partial UI Edit"}},
        )
        assert partial_save.status_code == 200, partial_save.text
        after_partial_save = client.get("/r1/career-profile")
        after_partial_save.raise_for_status()
        first_profile = after_partial_save.json()
        assert first_profile["experiences"], first_profile
        assert first_profile["education"], first_profile
        assert first_profile["skills"], first_profile

        # Persist a user correction, then explicitly confirm it.
        corrected_headline = "User Confirmed Headline"
        update = client.put(
            "/r1/career-profile",
            json={
                "profile": {
                    "headline": corrected_headline,
                    "professional_summary": "User-reviewed and corrected summary.",
                },
                "experiences": first_profile["experiences"],
                "education": first_profile["education"],
                "projects": first_profile["projects"],
                "certifications": first_profile["certifications"],
                "skills": first_profile["skills"],
            },
        )
        assert update.status_code == 200, update.text
        assert update.json()["saved"] is True

        confirm = client.post("/r1/career-profile/confirm")
        assert confirm.status_code == 200, confirm.text
        assert confirm.json()["confirmed"] is True

        confirmed = client.get("/r1/career-profile")
        confirmed.raise_for_status()
        assert confirmed.json()["confirmed"] is True
        assert confirmed.json()["profile"]["headline"] == corrected_headline

        # Editing a confirmed profile must clear confirmation until the user confirms again.
        revised_headline = "User Confirmed Headline - Revised"
        correction_after_confirmation = client.put(
            "/r1/career-profile",
            json={
                "profile": {**confirmed.json()["profile"], "headline": revised_headline},
                "experiences": confirmed.json()["experiences"],
                "education": confirmed.json()["education"],
                "projects": confirmed.json()["projects"],
                "certifications": confirmed.json()["certifications"],
                "skills": confirmed.json()["skills"],
            },
        )
        assert correction_after_confirmation.status_code == 200, correction_after_confirmation.text
        assert correction_after_confirmation.json()["confirmed"] is False
        unconfirmed = client.get("/r1/career-profile")
        assert unconfirmed.status_code == 200
        assert unconfirmed.json()["confirmed"] is False
        reconfirm = client.post("/r1/career-profile/confirm")
        assert reconfirm.status_code == 200 and reconfirm.json()["confirmed"] is True

        # R2 first vertical slice: target role -> JD requirements -> explainable assessment.
        role_response = client.post(
            "/r2/target-roles",
            json={"title": "Senior QA Automation Engineer", "seniority": "Senior", "work_mode": "remote"},
        )
        assert role_response.status_code == 201, role_response.text
        role_id = role_response.json()["id"]
        role_list = client.get("/r2/target-roles")
        assert role_list.status_code == 200 and any(item["id"] == role_id for item in role_list.json())
        role_read = client.get(f"/r2/target-roles/{role_id}")
        assert role_read.status_code == 200 and role_read.json()["title"] == "Senior QA Automation Engineer"
        role_patch = client.patch(f"/r2/target-roles/{role_id}", json={"location": "Remote"})
        assert role_patch.status_code == 200 and role_patch.json()["location"] == "Remote"
        source_response = client.post(
            f"/r2/target-roles/{role_id}/sources",
            json={
                "source_label": "CI acceptance job description",
                "source_text": (
                    "Requirements\n"
                    "- Python and SQL are required\n"
                    "- AWS knowledge is preferred\n"
                    "- Playwright experience is preferred\n"
                    "- Familiarity with proprietary internal platform Zeta"
                ),
            },
        )
        assert source_response.status_code == 201, source_response.text
        assert source_response.json()["requirement_count"] == 5
        assessment_response = client.post(f"/r2/target-roles/{role_id}/assessments")
        assert assessment_response.status_code == 201, assessment_response.text
        assessment = assessment_response.json()
        classifications = [item["classification"] for item in assessment["matches"]]
        assert classifications.count("strong") >= 2, assessment
        assert "missing" in classifications, assessment
        assert "adjacent" in classifications, assessment
        assert "unknown" in classifications, assessment
        assert assessment["source_content_hash"] == source_response.json()["content_hash"]
        retrieved_assessment = client.get(f"/r2/assessments/{assessment['id']}")
        assert retrieved_assessment.status_code == 200, retrieved_assessment.text

        # A second account must not be able to read the first user's target role.
        other = httpx.Client(base_url=BASE_URL, timeout=20)
        try:
            other_registration = other.post(
                "/auth/register",
                json={
                    "username": "ci_r2_other_user",
                    "email": "ci-r2-other@example.com",
                    "password": PASSWORD,
                },
            )
            assert other_registration.status_code == 201, other_registration.text
            forbidden_role = other.get(f"/r2/target-roles/{role_id}")
            assert forbidden_role.status_code == 404, forbidden_role.text
        finally:
            other.close()

        # A later resume must create new evidence without overwriting confirmed user data.
        second_resume = upload_resume(
            client,
            resume_lines("Candidate Two", "Product Analyst", "Different Company", "Tableau"),
        )
        after_second_upload = client.get("/r1/career-profile")
        after_second_upload.raise_for_status()
        final_profile = after_second_upload.json()
        assert final_profile["confirmed"] is True
        assert final_profile["profile"]["headline"] == revised_headline
        assert first_resume != second_resume

        print(
            "R1 E2E PASS:",
            {
                "user_id": user_id,
                "first_resume_id": first_resume,
                "second_resume_id": second_resume,
                "registration_login": "passed",
                "worker_extraction": "passed",
                "profile_correction": "passed",
                "profile_confirmation": "passed",
                "confirmed_profile_protection": "passed",
            },
        )


if __name__ == "__main__":
    main()
