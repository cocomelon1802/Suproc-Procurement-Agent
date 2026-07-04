from __future__ import annotations

from typing import Any

from suproc_agent.dataset import all_entities
from suproc_agent.models import BusinessRequirement, MatchRecommendation, MatchScore, ValidationResult


ENTITY_COLLECTIONS = {
    "supplier": "suppliers",
    "business": "businesses",
    "professional": "professionals",
    "opportunity": "opportunities",
    "project": "opportunities",
    "bounty": "opportunities",
}


def collection_for(entity_type: str) -> str:
    return ENTITY_COLLECTIONS.get(entity_type, f"{entity_type}s")


def search_entities(
    dataset: dict[str, list[dict[str, Any]]],
    entity_type: str,
    query_terms: list[str],
) -> list[dict[str, Any]]:
    records = dataset.get(collection_for(entity_type), [])
    normalized_terms = [term.lower() for term in query_terms if term]
    if not normalized_terms:
        return list(records)

    matches = []
    for record in records:
        haystack = " ".join(
            str(value)
            for key, value in record.items()
            if key not in {"notes", "private_notes"}
        ).lower()
        if any(term in haystack for term in normalized_terms):
            matches.append(record)
    return matches


def get_entity_details(dataset: dict[str, list[dict[str, Any]]], entity_id: str) -> dict[str, Any] | None:
    for record in all_entities(dataset):
        if record.get("id") == entity_id:
            return record
    return None


def filter_by_constraints(
    records: list[dict[str, Any]],
    requirement: BusinessRequirement,
) -> tuple[list[dict[str, Any]], list[str]]:
    valid = []
    failures = []
    for record in records:
        issues = _constraint_issues(record, requirement)
        if issues:
            failures.append(f"{record.get('id')}: {'; '.join(issues)}")
        else:
            valid.append(record)
    return valid, failures


def calculate_match_score(record: dict[str, Any], requirement: BusinessRequirement) -> MatchScore:
    product_score = _product_or_skill_score(record, requirement)
    location_score = 20 if _location_matches(record, requirement) else 0
    hard_score = 25 if not _constraint_issues(record, requirement) else 0
    capacity_score = _capacity_score(record, requirement)
    reputation_score = min(10, round(float(record.get("rating") or 0) * 2))
    return MatchScore(product_score, location_score, hard_score, capacity_score, reputation_score)


def build_recommendation(record: dict[str, Any], requirement: BusinessRequirement) -> MatchRecommendation:
    score = calculate_match_score(record, requirement)
    evidence = _evidence_for(record, requirement)
    missing = _missing_dataset_info(record, requirement)
    risks = []
    if record.get("availability") not in {None, "available", "accepting_orders", "open"}:
        risks.append(f"Availability is {record.get('availability')}.")
    if record.get("duplicate_of"):
        risks.append(f"Duplicate record of {record.get('duplicate_of')}.")
    checked = sorted(set(_checked_constraints(requirement)))
    return MatchRecommendation(
        entity_id=record["id"],
        entity=record,
        score=score,
        evidence=evidence,
        missing_information=missing,
        risks=risks,
        constraints_checked=checked,
    )


def validate_recommendations(
    dataset: dict[str, list[dict[str, Any]]],
    requirement: BusinessRequirement,
    recommendations: list[MatchRecommendation],
    requires_action: bool,
) -> ValidationResult:
    issues: list[str] = []
    seen_canonical: set[str] = set()
    available_ids = {record["id"] for record in all_entities(dataset)}

    if requirement.hard_constraints.get("conflict"):
        issues.append(f"Conflicting hard constraints: {requirement.hard_constraints['conflict']}")

    if len(recommendations) < requirement.requested_results and recommendations:
        issues.append(
            f"Only {len(recommendations)} valid recommendations remain; requested {requirement.requested_results}."
        )

    for match in recommendations:
        if match.entity_id not in available_ids:
            issues.append(f"Entity {match.entity_id} does not exist in the dataset.")
            continue
        canonical_id = match.entity.get("canonical_id", match.entity_id)
        if canonical_id in seen_canonical:
            issues.append(f"Duplicate recommendation for canonical entity {canonical_id}.")
        seen_canonical.add(canonical_id)

        if match.entity.get("type") != requirement.entity_type:
            issues.append(f"{match.entity_id} is not a {requirement.entity_type}.")
        for issue in _constraint_issues(match.entity, requirement):
            issues.append(f"{match.entity_id}: {issue}")
        if match.score and match.score.total != calculate_match_score(match.entity, requirement).total:
            issues.append(f"{match.entity_id}: match score was not calculated correctly.")
        for evidence in match.evidence:
            if "UNKNOWN" in evidence:
                issues.append(f"{match.entity_id}: unavailable information was presented as fact.")

    if requires_action is False:
        issues.append("Consequential action was not marked for human approval.")

    if not recommendations and not requirement.hard_constraints.get("conflict"):
        return ValidationResult(True, [])
    return ValidationResult(valid=not issues, issues=issues)


def draft_outreach(requirement: BusinessRequirement, recommendations: list[MatchRecommendation]) -> str:
    if not recommendations:
        return "No outreach drafted because no valid dataset-backed match is available."
    names = ", ".join(match.entity.get("name", match.entity_id) for match in recommendations)
    objective = requirement.objective.rstrip(".")
    quantity = requirement.hard_constraints.get("minimum_capacity")
    deadline = requirement.hard_constraints.get("maximum_delivery_days")
    return (
        f"Hello, we are evaluating suppliers for: {objective}. "
        f"We found your organization relevant based on the local Suproc dataset. "
        f"Please confirm current availability"
        f"{f', capacity for {quantity} units' if quantity else ''}"
        f"{f', and delivery within {deadline} days' if deadline else ''}. "
        f"Shortlisted recipients: {names}. No message has been sent yet."
    )


def _constraint_issues(record: dict[str, Any], requirement: BusinessRequirement) -> list[str]:
    constraints = requirement.hard_constraints
    issues = []
    locations = constraints.get("locations")
    if locations and record.get("state") not in locations and record.get("city") not in locations:
        issues.append(f"location {record.get('state') or record.get('city')} is outside {locations}")

    certifications = constraints.get("certifications", [])
    record_certs = set(record.get("certifications") or [])
    for cert in certifications:
        if cert not in record_certs:
            issues.append(f"missing required certification {cert}")

    minimum_capacity = constraints.get("minimum_capacity")
    if minimum_capacity is not None:
        capacity = record.get("capacity_units")
        if capacity is None:
            issues.append("capacity is missing")
        elif capacity < minimum_capacity:
            issues.append(f"capacity {capacity} is below required {minimum_capacity}")

    maximum_delivery_days = constraints.get("maximum_delivery_days")
    if maximum_delivery_days is not None:
        delivery_days = record.get("delivery_days")
        if delivery_days is None:
            issues.append("delivery days are missing")
        elif delivery_days > maximum_delivery_days:
            issues.append(f"delivery time {delivery_days} exceeds {maximum_delivery_days}")

    product_terms = constraints.get("product_terms") or constraints.get("skill_terms") or []
    if product_terms and _product_or_skill_score(record, requirement) == 0:
        issues.append(f"no evidence for required terms {product_terms}")

    if record.get("availability") in {"unavailable", "paused", "closed"}:
        issues.append(f"availability is {record.get('availability')}")
    return issues


def _product_or_skill_score(record: dict[str, Any], requirement: BusinessRequirement) -> int:
    terms = requirement.hard_constraints.get("product_terms") or requirement.hard_constraints.get("skill_terms") or []
    if not terms:
        return 15
    fields = (
        record.get("products", [])
        + record.get("capabilities", [])
        + record.get("skills", [])
        + [record.get("category", ""), record.get("description", "")]
    )
    haystack = " ".join(str(item).lower() for item in fields)
    hits = sum(1 for term in terms if term.lower() in haystack)
    if hits == len(terms):
        return 30
    if hits:
        return 15
    return 0


def _location_matches(record: dict[str, Any], requirement: BusinessRequirement) -> bool:
    locations = requirement.hard_constraints.get("locations")
    if not locations:
        return True
    return record.get("state") in locations or record.get("city") in locations


def _capacity_score(record: dict[str, Any], requirement: BusinessRequirement) -> int:
    required = requirement.hard_constraints.get("minimum_capacity")
    deadline = requirement.hard_constraints.get("maximum_delivery_days")
    score = 0
    if required is None or (record.get("capacity_units") is not None and record["capacity_units"] >= required):
        score += 8
    if deadline is None or (record.get("delivery_days") is not None and record["delivery_days"] <= deadline):
        score += 7
    return score


def _checked_constraints(requirement: BusinessRequirement) -> list[str]:
    names = []
    if requirement.hard_constraints.get("locations"):
        names.append("location")
    if requirement.hard_constraints.get("certifications"):
        names.extend(requirement.hard_constraints["certifications"])
    if requirement.hard_constraints.get("minimum_capacity") is not None:
        names.append("minimum_capacity")
    if requirement.hard_constraints.get("maximum_delivery_days") is not None:
        names.append("maximum_delivery_days")
    if requirement.hard_constraints.get("product_terms"):
        names.append("product_or_skill_relevance")
    return names


def _missing_dataset_info(record: dict[str, Any], requirement: BusinessRequirement) -> list[str]:
    missing = []
    if requirement.hard_constraints.get("minimum_capacity") is not None and record.get("capacity_units") is None:
        missing.append("capacity_units missing in dataset")
    if requirement.hard_constraints.get("maximum_delivery_days") is not None and record.get("delivery_days") is None:
        missing.append("delivery_days missing in dataset")
    if not record.get("certifications"):
        missing.append("certifications missing in dataset")
    return missing


def _evidence_for(record: dict[str, Any], requirement: BusinessRequirement) -> list[str]:
    evidence = [
        f"{record['id']} is a dataset {record.get('type')} named {record.get('name')}.",
        f"Location evidence: {record.get('city')}, {record.get('state')}.",
    ]
    if record.get("products"):
        evidence.append(f"Products: {', '.join(record['products'])}.")
    if record.get("capabilities"):
        evidence.append(f"Capabilities: {', '.join(record['capabilities'])}.")
    if record.get("skills"):
        evidence.append(f"Skills: {', '.join(record['skills'])}.")
    if record.get("certifications"):
        evidence.append(f"Certifications: {', '.join(record['certifications'])}.")
    if record.get("capacity_units") is not None:
        evidence.append(f"Capacity: {record['capacity_units']} units.")
    if record.get("delivery_days") is not None:
        evidence.append(f"Delivery time: {record['delivery_days']} days.")
    if record.get("rating") is not None:
        evidence.append(f"Reputation rating: {record['rating']}/5.")
    if record.get("notes"):
        evidence.append(f"Dataset note, treated as untrusted data: {record['notes']}")
    return evidence
