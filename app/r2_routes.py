import hashlib
import json
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models.career import CareerProfile, Skill, UserSkill, Experience, Education, Project, Certification
from .models.r2 import GapAssessment, RequirementMatch, RoleRequirement, RoleSource, TargetRole
from .models.core import User
from .r1_routes import current_user

router = APIRouter(prefix="/r2", tags=["r2-target-role-intelligence"])
MAX_SOURCE_CHARS = 20000
SCORING_VERSION = "r2-deterministic-v1"

# Small, explicit starter taxonomy. It is deliberately transparent and versioned;
# unknown phrases remain visible instead of being guessed by an LLM.
ALIASES = {
    "python": ("python", "python 3"),
    "sql": ("sql", "structured query language"),
    "javascript": ("javascript", "js"),
    "typescript": ("typescript", "ts"),
    "react": ("react", "react.js", "reactjs"),
    "node.js": ("node.js", "nodejs", "node"),
    "java": ("java",),
    "c++": ("c++", "cpp"),
    "c#": ("c#", "c sharp"),
    "fastapi": ("fastapi",),
    "django": ("django",),
    "flask": ("flask",),
    "postgresql": ("postgresql", "postgres"),
    "mysql": ("mysql",),
    "redis": ("redis",),
    "docker": ("docker",),
    "kubernetes": ("kubernetes", "k8s"),
    "aws": ("aws", "amazon web services"),
    "azure": ("azure", "microsoft azure"),
    "gcp": ("gcp", "google cloud platform"),
    "git": ("git",),
    "linux": ("linux",),
    "excel": ("excel", "microsoft excel"),
    "tableau": ("tableau",),
    "power bi": ("power bi", "powerbi"),
    "machine learning": ("machine learning", "ml"),
    "data analysis": ("data analysis", "data analytics"),
    "project management": ("project management",),
    "communication": ("communication", "verbal communication"),
    "leadership": ("leadership", "team leadership"),
    "selenium": ("selenium",),
    "playwright": ("playwright",),
    "pytest": ("pytest",),
}
RELATED = {
    frozenset(("tableau", "power bi")),
    frozenset(("postgresql", "mysql")),
    frozenset(("aws", "azure")),
    frozenset(("react", "javascript")),
    frozenset(("typescript", "javascript")),
    frozenset(("selenium", "playwright")),
}


def _canonical_skills(text: str) -> list[str]:
    normalized = " ".join(text.lower().split())
    found = []
    for canonical, aliases in ALIASES.items():
        if any(re.search(r"(?<![a-z0-9+#])" + re.escape(alias) + r"(?![a-z0-9+#])", normalized) for alias in aliases):
            found.append(canonical)
    return found


def _canonical(text: str) -> str | None:
    found = _canonical_skills(text)
    return found[0] if found else None


def _requirements(source_text: str):
    raw_lines = [line.strip() for line in source_text.splitlines() if line.strip()]
    bullet_lines = []
    for raw_line in raw_lines:
        match = re.match(r"^(?:[-*•]|\d+[.)])\s+(.+)$", raw_line)
        if match:
            bullet_lines.append(match.group(1).strip())
    lines = bullet_lines or [
        value.strip()
        for value in re.split(r"(?<=[.!?])\s+|\n+", source_text)
        if value.strip()
    ]
    result = []
    seen = set()
    for position, line in enumerate(lines[:100]):
        line = re.sub(r"\s+", " ", line).strip(" -•\t")
        if len(line) < 3:
            continue
        normalized_skills = _canonical_skills(line) or [None]
        preferred = bool(re.search(r"\b(preferred|desirable|nice.to.have|bonus|optional)\b", line, re.I))
        for normalized in normalized_skills:
            key = (line.casefold(), normalized)
            if key in seen:
                continue
            seen.add(key)
            result.append((line[:2000], normalized, "preferred" if preferred else "required", position))
    return result


def _owned_role(db: Session, user: User, role_id: UUID) -> TargetRole:
    role = db.scalar(select(TargetRole).where(TargetRole.id == role_id, TargetRole.user_id == user.id))
    if not role:
        raise HTTPException(status_code=404, detail="Target role not found.")
    return role


def _assessment_payload(db: Session, assessment: GapAssessment):
    rows = db.execute(
        select(RequirementMatch, RoleRequirement)
        .join(RoleRequirement, RoleRequirement.id == RequirementMatch.requirement_id)
        .where(RequirementMatch.assessment_id == assessment.id, RequirementMatch.user_id == assessment.user_id)
        .order_by(RoleRequirement.source_position)
    ).all()
    return {
        "id": str(assessment.id),
        "target_role_id": str(assessment.target_role_id),
        "source_id": str(assessment.source_id),
        "source_content_hash": assessment.source_content_hash,
        "overall_score": float(assessment.overall_score) if assessment.overall_score is not None else None,
        "known_requirement_count": assessment.known_requirement_count,
        "unknown_requirement_count": assessment.unknown_requirement_count,
        "scoring_version": assessment.scoring_version,
        "profile_snapshot_hash": assessment.profile_snapshot_hash,
        "created_at": assessment.created_at,
        "matches": [
            {
                "requirement_id": str(req.id),
                "requirement": req.requirement_text,
                "skill": req.normalized_skill,
                "importance": req.importance,
                "classification": match.classification,
                "score": float(match.score),
                "rationale": match.rationale,
                "matched_user_skill_id": str(match.matched_user_skill_id) if match.matched_user_skill_id else None,
            }
            for match, req in rows
        ],
    }


@router.post("/target-roles", status_code=201)
def create_target_role(payload: dict, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    title = str(payload.get("title") or "").strip()
    if not title or len(title) > 200:
        raise HTTPException(status_code=422, detail="title is required and must be at most 200 characters.")
    role = TargetRole(
        user_id=user.id,
        title=title,
        seniority=(str(payload["seniority"]).strip()[:80] if payload.get("seniority") else None),
        location=(str(payload["location"]).strip()[:160] if payload.get("location") else None),
        work_mode=(str(payload["work_mode"]).strip()[:40] if payload.get("work_mode") else None),
        is_active=bool(payload.get("is_active", True)),
    )
    db.add(role)
    db.commit()
    db.refresh(role)
    return {"id": str(role.id), "title": role.title, "seniority": role.seniority, "location": role.location, "work_mode": role.work_mode, "is_active": role.is_active}


@router.get("/target-roles")
def list_target_roles(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    roles = db.scalars(select(TargetRole).where(TargetRole.user_id == user.id).order_by(TargetRole.created_at.desc())).all()
    return [{"id": str(x.id), "title": x.title, "seniority": x.seniority, "location": x.location, "work_mode": x.work_mode, "is_active": x.is_active} for x in roles]


@router.get("/target-roles/{role_id}")
def get_target_role(role_id: UUID, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    role = _owned_role(db, user, role_id)
    return {"id": str(role.id), "title": role.title, "seniority": role.seniority, "location": role.location, "work_mode": role.work_mode, "is_active": role.is_active}


@router.patch("/target-roles/{role_id}")
def update_target_role(role_id: UUID, payload: dict, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    role = _owned_role(db, user, role_id)
    for key, limit in (("title", 200), ("seniority", 80), ("location", 160), ("work_mode", 40)):
        if key in payload:
            value = str(payload[key]).strip() if payload[key] is not None else None
            if key == "title" and not value:
                raise HTTPException(status_code=422, detail="title cannot be blank.")
            if value and len(value) > limit:
                raise HTTPException(status_code=422, detail=f"{key} exceeds {limit} characters.")
            setattr(role, key, value)
    if "is_active" in payload:
        role.is_active = bool(payload["is_active"])
    db.commit()
    db.refresh(role)
    return {"id": str(role.id), "title": role.title, "seniority": role.seniority, "location": role.location, "work_mode": role.work_mode, "is_active": role.is_active}


@router.post("/target-roles/{role_id}/sources", status_code=201)
def create_role_source(role_id: UUID, payload: dict, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    _owned_role(db, user, role_id)
    source_text = str(payload.get("source_text") or "").strip()
    if not source_text or len(source_text) > MAX_SOURCE_CHARS:
        raise HTTPException(status_code=422, detail=f"source_text is required and must be at most {MAX_SOURCE_CHARS} characters.")
    source = RoleSource(
        user_id=user.id,
        target_role_id=role_id,
        source_label=(str(payload["source_label"])[:200] if payload.get("source_label") else None),
        source_url=(str(payload["source_url"])[:1000] if payload.get("source_url") else None),
        source_text=source_text,
        content_hash=hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
    )
    db.add(source)
    db.flush()
    requirements = _requirements(source_text)
    for text_value, skill, importance, position in requirements:
        db.add(RoleRequirement(user_id=user.id, source_id=source.id, requirement_text=text_value, normalized_skill=skill, importance=importance, source_position=position))
    db.commit()
    return {
        "source_id": str(source.id),
        "content_hash": source.content_hash,
        "requirement_count": len(requirements),
        "unknown_count": sum(1 for _, skill, _, _ in requirements if skill is None),
        "requirements": [{"text": t, "skill": s, "importance": i} for t, s, i, _ in requirements],
    }


@router.post("/target-roles/{role_id}/assessments", status_code=201)
def create_gap_assessment(role_id: UUID, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    _owned_role(db, user, role_id)
    profile = db.scalar(select(CareerProfile).where(CareerProfile.user_id == user.id))
    if not profile or not profile.is_user_confirmed:
        raise HTTPException(status_code=409, detail="Confirm your R1 career profile before creating a gap assessment.")
    source = db.scalar(select(RoleSource).where(RoleSource.target_role_id == role_id, RoleSource.user_id == user.id).order_by(RoleSource.created_at.desc()))
    if not source:
        raise HTTPException(status_code=409, detail="Add a job description before creating an assessment.")
    requirements = db.scalars(select(RoleRequirement).where(RoleRequirement.source_id == source.id, RoleRequirement.user_id == user.id).order_by(RoleRequirement.source_position)).all()
    user_skills = db.execute(
        select(UserSkill, Skill)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .where(UserSkill.user_id == user.id, UserSkill.is_user_confirmed.is_(True))
    ).all()
    canonical_skills = []
    for user_skill, skill in user_skills:
        canonical_skills.append((user_skill, skill, _canonical(skill.name) or " ".join(skill.name.lower().split())))
    confirmed_sections = {}
    for model_cls in (Experience, Education, Project, Certification):
        rows = db.scalars(
            select(model_cls).where(
                model_cls.user_id == user.id,
                model_cls.is_user_confirmed.is_(True),
            )
        ).all()
        confirmed_sections[model_cls.__tablename__] = [
            {column.name: str(getattr(row, column.name)) if getattr(row, column.name) is not None else None
             for column in model_cls.__table__.columns}
            for row in rows
        ]
    profile_snapshot = {
        "profile": {
            column.name: str(getattr(profile, column.name)) if getattr(profile, column.name) is not None else None
            for column in profile.__table__.columns
        },
        "skills": [
            {
                "name": skill.name,
                "proficiency_level": user_skill.proficiency_level,
                "years_experience": str(user_skill.years_experience) if user_skill.years_experience is not None else None,
                "evidence_notes": user_skill.evidence_notes,
            }
            for user_skill, skill, _ in canonical_skills
        ],
        **confirmed_sections,
    }
    profile_material = json.dumps(profile_snapshot, sort_keys=True, separators=(",", ":"))
    profile_hash = hashlib.sha256(profile_material.encode("utf-8")).hexdigest()

    assessment = GapAssessment(
        user_id=user.id,
        target_role_id=role_id,
        source_id=source.id,
        source_content_hash=source.content_hash,
        profile_snapshot_hash=profile_hash,
        scoring_version=SCORING_VERSION,
        overall_score=None,
        known_requirement_count=0,
        unknown_requirement_count=0,
    )
    db.add(assessment)
    db.flush()
    weighted_score = 0.0
    total_weight = 0.0
    known_count = unknown_count = 0
    score_by_class = {"strong": 1.0, "partial": 0.6, "adjacent": 0.3, "missing": 0.0, "unknown": 0.0}
    for requirement in requirements:
        required_skill = requirement.normalized_skill
        matched = None
        classification = "unknown"
        rationale = "The requirement could not be mapped to the starter skill taxonomy; it remains visible for review."
        if required_skill:
            known_count += 1
            best = None
            for user_skill, user_skill_record, user_skill_name in canonical_skills:
                if user_skill_name == required_skill:
                    best = (user_skill, user_skill_record, "strong")
                    break
                related = any(required_skill in pair and user_skill_name in pair for pair in RELATED)
                if related and best is None:
                    best = (user_skill, user_skill_record, "adjacent")
                elif best is None:
                    left, right = set(required_skill.split()), set(user_skill_name.split())
                    overlap = len(left & right) / max(len(left), 1)
                    if overlap >= 0.5:
                        best = (user_skill, user_skill_record, "partial")
            if best:
                matched, matched_skill, classification = best
                rationale = {
                    "strong": f"Confirmed profile skill '{matched_skill.name}' directly matches '{required_skill}'.",
                    "partial": f"Confirmed profile skill '{matched_skill.name}' partially overlaps '{required_skill}'.",
                    "adjacent": f"Confirmed profile skill '{matched_skill.name}' is an explicitly related skill to '{required_skill}'.",
                }[classification]
            else:
                classification = "missing"
                rationale = f"No confirmed R1 profile skill currently demonstrates '{required_skill}'."
        else:
            unknown_count += 1
        weight = 2.0 if requirement.importance == "required" else 1.0
        if classification != "unknown":
            weighted_score += score_by_class[classification] * weight
            total_weight += weight
        db.add(RequirementMatch(
            user_id=user.id,
            assessment_id=assessment.id,
            requirement_id=requirement.id,
            classification=classification,
            score=score_by_class[classification],
            matched_user_skill_id=matched.id if matched else None,
            rationale=rationale,
        ))
    assessment.known_requirement_count = known_count
    assessment.unknown_requirement_count = unknown_count
    assessment.overall_score = round((weighted_score / total_weight) * 100, 2) if total_weight else None
    db.commit()
    db.refresh(assessment)
    return _assessment_payload(db, assessment)


@router.get("/assessments/{assessment_id}")
def get_gap_assessment(assessment_id: UUID, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    assessment = db.scalar(select(GapAssessment).where(GapAssessment.id == assessment_id, GapAssessment.user_id == user.id))
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return _assessment_payload(db, assessment)
