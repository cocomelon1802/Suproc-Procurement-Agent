from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class BusinessRequirement:
    objective: str
    entity_type: str
    hard_constraints: dict[str, Any]
    preferences: dict[str, Any]
    requested_results: int = 3
    raw_request: str = ""


@dataclass
class ExecutionPlan:
    steps: list[str]


@dataclass
class MatchScore:
    product_or_skill_relevance: int
    location_suitability: int
    hard_constraint_compliance: int
    availability_or_capacity: int
    reputation: int

    @property
    def total(self) -> int:
        return (
            self.product_or_skill_relevance
            + self.location_suitability
            + self.hard_constraint_compliance
            + self.availability_or_capacity
            + self.reputation
        )

    def to_dict(self) -> dict[str, int]:
        values = asdict(self)
        values["total"] = self.total
        return values


@dataclass
class MatchRecommendation:
    entity_id: str
    entity: dict[str, Any]
    score: MatchScore | None
    evidence: list[str]
    missing_information: list[str]
    risks: list[str]
    constraints_checked: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "name": self.entity.get("name"),
            "score": self.score.to_dict() if self.score else None,
            "evidence": self.evidence,
            "missing_information": self.missing_information,
            "risks": self.risks,
            "constraints_checked": self.constraints_checked,
        }


@dataclass
class ValidationResult:
    valid: bool
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AgentResponse:
    requirement: BusinessRequirement
    plan: ExecutionPlan
    recommended_matches: list[MatchRecommendation]
    constraints_checked: list[str]
    missing_information: list[str]
    risks_or_uncertainties: list[str]
    recommended_next_action: str
    draft_outreach_message: str
    validation: ValidationResult
    human_approval_required: bool
    status: str
    correction_attempts: int = 0
    correction_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "interpreted_business_requirement": asdict(self.requirement),
            "plan_followed": self.plan.steps,
            "recommended_matches": [match.to_dict() for match in self.recommended_matches],
            "constraints_checked": self.constraints_checked,
            "missing_information": self.missing_information,
            "risks_or_uncertainties": self.risks_or_uncertainties,
            "recommended_next_action": self.recommended_next_action,
            "draft_outreach_message": self.draft_outreach_message,
            "validation_status": self.validation.to_dict(),
            "human_approval_required": self.human_approval_required,
            "status": self.status,
            "correction_attempts": self.correction_attempts,
            "correction_notes": self.correction_notes,
        }
