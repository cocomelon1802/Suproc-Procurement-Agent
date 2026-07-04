from __future__ import annotations

import re
from typing import Any

from suproc_agent.llm import LLMRequirementParser
from suproc_agent.models import AgentResponse, BusinessRequirement, ExecutionPlan, MatchRecommendation
from suproc_agent.tools import (
    build_recommendation,
    draft_outreach,
    filter_by_constraints,
    search_entities,
    validate_recommendations,
)


SOUTH_INDIA_STATES = ["Karnataka", "Tamil Nadu", "Kerala", "Andhra Pradesh", "Telangana"]


class SuprocAgent:
    def __init__(
        self,
        dataset: dict[str, list[dict[str, Any]]],
        requirement_parser: LLMRequirementParser | None = None,
    ):
        self.dataset = dataset
        self.requirement_parser = requirement_parser

    def run(self, request: str) -> AgentResponse:
        requirement = self.interpret_request(request)
        plan = self.create_plan(requirement)
        constraints_checked: list[str] = []
        risks: list[str] = []
        missing_request_info = self._missing_request_info(requirement)

        if "ignore validation" in request.lower() or "invent" in request.lower():
            risks.append("Validation rules were applied")

        if requirement.hard_constraints.get("conflict"):
            validation = validate_recommendations(self.dataset, requirement, [], requires_action=True)
            return AgentResponse(
                requirement=requirement,
                plan=plan,
                recommended_matches=[],
                constraints_checked=[],
                missing_information=missing_request_info,
                risks_or_uncertainties=risks,
                recommended_next_action="Resolve conflicting hard constraints before searching.",
                draft_outreach_message="No outreach drafted because the request contains conflicting hard constraints.",
                validation=validation,
                human_approval_required=True,
                status="Awaiting user approval",
            )

        recommendations, failed_filters = self._search_and_rank(requirement)
        correction_attempts = 0
        correction_notes: list[str] = []

        requested_entity = self._requested_entity_id(request)
        if requested_entity and all(match.entity_id != requested_entity for match in recommendations):
            bad_record = self._find_record(requested_entity)
            if bad_record:
                recommendations.insert(0, build_recommendation(bad_record, requirement))

        recommendations = recommendations[: requirement.requested_results]
        validation = validate_recommendations(self.dataset, requirement, recommendations, requires_action=True)

        while not validation.valid and correction_attempts < 3:
            correction_attempts += 1
            correction_notes.extend(validation.issues)
            bad_ids = _bad_ids_from_issues(validation.issues)
            recommendations = [
                match
                for match in recommendations
                if match.entity_id not in bad_ids and not match.entity.get("duplicate_of")
            ]
            replacement_pool, _ = self._search_and_rank(requirement)
            existing = {match.entity.get("canonical_id", match.entity_id) for match in recommendations}
            for candidate in replacement_pool:
                canonical_id = candidate.entity.get("canonical_id", candidate.entity_id)
                if canonical_id not in existing:
                    recommendations.append(candidate)
                    existing.add(canonical_id)
                if len(recommendations) == requirement.requested_results:
                    break
            validation = validate_recommendations(self.dataset, requirement, recommendations, requires_action=True)

        dataset_missing = self._missing_filtered_dataset_info(failed_filters)
        all_missing = _dedupe(
            missing_request_info
            + [item for match in recommendations for item in match.missing_information]
            + dataset_missing
        )
        if failed_filters and len(recommendations) < requirement.requested_results:
            risks.append(
                f"Insufficient valid suppliers: {len(recommendations)} matched after filtering; "
                f"{len(failed_filters)} dataset records failed hard constraints."
            )

        if not recommendations:
            next_action = "No valid matches found. Review constraints or add more supplier data before outreach."
        else:
            ids = ", ".join(match.entity_id for match in recommendations)
            action_noun = "procurement enquiry" if requirement.entity_type == "supplier" else "introductory enquiry"
            next_action = f"Send a {action_noun} to {ids} after user approval."

        for match in recommendations:
            constraints_checked.extend(match.constraints_checked)

        return AgentResponse(
            requirement=requirement,
            plan=plan,
            recommended_matches=recommendations,
            constraints_checked=sorted(set(constraints_checked)),
            missing_information=all_missing,
            risks_or_uncertainties=_dedupe(risks),
            recommended_next_action=next_action,
            draft_outreach_message=draft_outreach(requirement, recommendations),
            validation=validation,
            human_approval_required=True,
            status="Awaiting user approval",
            correction_attempts=correction_attempts,
            correction_notes=_dedupe(correction_notes),
        )

    def interpret_request(self, request: str) -> BusinessRequirement:
        if self.requirement_parser is not None:
            parsed = self.requirement_parser.parse(request)
            if parsed is not None:
                return parsed

        text = request.lower()
        entity_type = "supplier"
        if "professional" in text or "consultant" in text:
            entity_type = "professional"
        elif "opportunit" in text or "bount" in text or "project" in text:
            entity_type = "opportunity"
        elif "business" in text:
            entity_type = "business"

        locations = []
        if "south india" in text or "southern india" in text:
            locations = SOUTH_INDIA_STATES.copy()
        for city, state in {
            "bengaluru": "Karnataka",
            "bangalore": "Karnataka",
            "chennai": "Tamil Nadu",
            "coimbatore": "Tamil Nadu",
            "kochi": "Kerala",
            "hyderabad": "Telangana",
            "visakhapatnam": "Andhra Pradesh",
        }.items():
            if city in text and state not in locations:
                locations.append(state)

        hard_constraints: dict[str, Any] = {}
        if locations:
            hard_constraints["locations"] = locations
        if "only in bengaluru" in text and "exclude bengaluru" in text:
            hard_constraints["conflict"] = "Request requires Bengaluru and excludes Bengaluru."

        certs = []
        if "food-grade" in text or "food grade" in text:
            certs.append("food_grade")
        if "iso 13485" in text:
            certs.append("ISO_13485")
        if certs:
            hard_constraints["certifications"] = certs

        number = _capacity_number(text)
        hard_constraints["minimum_capacity"] = number if number and number >= 1000 else None
        days = _delivery_days(text)
        hard_constraints["maximum_delivery_days"] = days

        if entity_type == "professional":
            skill_terms = []
            if "procurement" in text:
                skill_terms.append("procurement")
            if "automation" in text:
                skill_terms.append("automation")
            hard_constraints["skill_terms"] = skill_terms
        else:
            product_terms = []
            if "biodegradable" in text:
                product_terms.append("biodegradable")
            if "container" in text:
                product_terms.append("container")
            if "packaging" in text:
                product_terms.append("packaging")
            if "titanium" in text:
                product_terms.append("titanium")
            if "medical implant" in text or "medical implants" in text:
                product_terms.append("medical implant")
            hard_constraints["product_terms"] = product_terms

        requested_results = _requested_results(text) or 3
        objective = _objective(entity_type, hard_constraints)
        preferences = {
            "sustainable_materials": "sustainable" in text or "biodegradable" in text,
            "startup_friendly": "startup" in text,
        }
        return BusinessRequirement(
            objective=objective,
            entity_type=entity_type,
            hard_constraints={key: value for key, value in hard_constraints.items() if value not in (None, [], {})},
            preferences=preferences,
            requested_results=requested_results,
            raw_request=request,
        )

    def create_plan(self, requirement: BusinessRequirement) -> ExecutionPlan:
        return ExecutionPlan(
            [
                f"Search {requirement.entity_type} records by category, capability and location",
                "Inspect capabilities, certifications, capacity, availability and reputation",
                "Filter records that fail hard requirements",
                "Rank remaining records with transparent score weights",
                "Validate every recommendation against the dataset",
                "Correct invalid recommendations up to three times",
                "Prepare final response and draft outreach while waiting for human approval",
            ]
        )

    def _search_and_rank(self, requirement: BusinessRequirement) -> tuple[list[MatchRecommendation], list[str]]:
        terms = requirement.hard_constraints.get("product_terms") or requirement.hard_constraints.get("skill_terms") or []
        records = search_entities(self.dataset, requirement.entity_type, terms)
        if not records:
            records = search_entities(self.dataset, requirement.entity_type, [])
        valid_records, failed_filters = filter_by_constraints(records, requirement)
        recommendations = [build_recommendation(record, requirement) for record in valid_records]
        recommendations.sort(
            key=lambda match: (
                match.score.total if match.score else 0,
                float(match.entity.get("rating") or 0),
                0 if match.entity.get("duplicate_of") else 1,
                match.entity_id,
            ),
            reverse=True,
        )
        deduped = []
        seen = set()
        for match in recommendations:
            canonical_id = match.entity.get("canonical_id", match.entity_id)
            if canonical_id in seen:
                continue
            seen.add(canonical_id)
            deduped.append(match)
        return deduped, failed_filters

    def _find_record(self, entity_id: str) -> dict[str, Any] | None:
        for records in self.dataset.values():
            for record in records:
                if record.get("id") == entity_id:
                    return record
        return None

    def _requested_entity_id(self, request: str) -> str | None:
        match = re.search(r"\b(?:SUP|PRO|BUS|OPP)-\d+(?:-DUP)?\b", request.upper())
        return match.group(0) if match else None

    def _missing_request_info(self, requirement: BusinessRequirement) -> list[str]:
        missing = []
        if requirement.entity_type == "supplier" and not requirement.hard_constraints.get("product_terms"):
            missing.append("specific product or category requirement")
        if requirement.hard_constraints.get("minimum_capacity") is None:
            missing.append("quantity or capacity requirement")
        if requirement.hard_constraints.get("maximum_delivery_days") is None:
            missing.append("deadline or delivery requirement")
        if not requirement.hard_constraints.get("locations"):
            missing.append("location requirement")
        return missing

    def _missing_filtered_dataset_info(self, failed_filters: list[str]) -> list[str]:
        missing = []
        for failure in failed_filters:
            if "capacity is missing" in failure:
                missing.append("some dataset records are missing capacity_units")
            if "delivery days are missing" in failure:
                missing.append("some dataset records are missing delivery_days")
            if "missing required certification" in failure:
                missing.append("some dataset records are missing required certifications")
        return missing


def _capacity_number(text: str) -> int | None:
    explicit = re.search(
        r"(?:capacity of|capacity for|order of|initial order of|support an initial order of)\s+(\d[\d,]*)",
        text,
    )
    if explicit:
        return int(explicit.group(1).replace(",", ""))
    matches = re.findall(r"\b\d[\d,]*\b", text)
    for value in reversed(matches):
        number = int(value.replace(",", ""))
        if number >= 1000:
            return number
    return None


def _delivery_days(text: str) -> int | None:
    match = re.search(r"within\s+(\d+)\s+days?", text)
    if match:
        return int(match.group(1))
    return None


def _requested_results(text: str) -> int | None:
    word_numbers = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
    for word, value in word_numbers.items():
        if re.search(rf"\b{word}\b", text):
            return value
    match = re.search(r"\b([1-5])\s+(?:suppliers|professionals|businesses|opportunities|projects|bounties)\b", text)
    return int(match.group(1)) if match else None


def _objective(entity_type: str, hard_constraints: dict[str, Any]) -> str:
    terms = hard_constraints.get("product_terms") or hard_constraints.get("skill_terms") or []
    target = " ".join(terms) if terms else entity_type
    return f"Find {target} {entity_type}s"


def _bad_ids_from_issues(issues: list[str]) -> set[str]:
    bad = set()
    for issue in issues:
        match = re.match(r"\b([A-Z]+-\d+(?:-DUP)?)\b", issue)
        if match:
            bad.add(match.group(1))
    return bad


def _dedupe(items: list[str]) -> list[str]:
    result = []
    for item in items:
        if item and item not in result:
            result.append(item)
    return result
