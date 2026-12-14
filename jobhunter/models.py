# -*- coding: utf-8 -*-
"""Typed records shared by the engine and the CLI."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

from .util import compact, salary_band


@dataclass
class JobPosting:
    title: str = ""
    company: str = ""
    company_type: str = "unknown"
    industry: str = ""
    location: str = ""
    salary_text: str = ""
    salary: dict = field(default_factory=dict)
    degree_req: str = ""
    major_req: str = ""
    years_min: float | None = None
    years_max: float | None = None
    skills_required: list = field(default_factory=list)
    skills_preferred: list = field(default_factory=list)
    responsibilities: list = field(default_factory=list)
    requirements: list = field(default_factory=list)
    benefits: list = field(default_factory=list)
    job_type: str = "experienced"
    seniority: str = ""
    source: str = ""
    url: str = ""
    posted_at: str = ""
    deadline: str = ""
    warnings: list = field(default_factory=list)
    red_flags: list = field(default_factory=list)
    raw_text: str = ""
    id: str = ""

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        salary = data.get("salary") or {}
        if not isinstance(salary, dict):
            salary = {}
        allowed = {f for f in cls.__dataclass_fields__}
        kwargs = {k: v for k, v in data.items() if k in allowed}
        obj = cls(**kwargs)
        if obj.job_type == "social":
            obj.job_type = "experienced"
        obj.salary = salary
        for key in ("skills_required", "skills_preferred", "responsibilities",
                    "requirements", "benefits", "warnings", "red_flags"):
            value = getattr(obj, key)
            if not isinstance(value, list):
                setattr(obj, key, [compact(x) for x in str(value).split(";") if compact(x)])
        return obj

    def to_dict(self):
        data = asdict(self)
        data["salary_band"] = salary_band(self.salary)
        return data

    @property
    def label(self):
        return " / ".join(x for x in (self.company, self.title) if x) or "(未命名岗位)"


@dataclass
class MatchResult:
    job_id: str = ""
    job_title: str = ""
    company: str = ""
    score: int = 0
    tier: str = "待定"
    confidence: int = 0
    components: dict = field(default_factory=dict)
    blockers: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    strengths: list = field(default_factory=list)
    recommendations: list = field(default_factory=list)
    reasons: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


@dataclass
class Application:
    id: str = ""
    company: str = ""
    title: str = ""
    url: str = ""
    source: str = ""
    status: str = "saved"
    applied_at: str = ""
    next_action: str = ""
    next_action_at: str = ""
    salary: str = ""
    match_score: int | None = None
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""
    history: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        allowed = {f for f in cls.__dataclass_fields__}
        obj = cls(**{k: v for k, v in data.items() if k in allowed})
        if not isinstance(obj.history, list):
            obj.history = []
        return obj

    def to_dict(self):
        return asdict(self)


# LOGGING_AND_COMMENTS_DECISIONS
# records only; no logging. from_dict tolerates extra keys because the agent may
# attach evidence fields (source_url/notes) that newer versions can ignore safely.
