from __future__ import annotations

import json
import urllib.request
from typing import Any, Protocol

from suproc_agent.models import BusinessRequirement


class OllamaLikeClient(Protocol):
    def chat(self, model: str, messages: list[dict[str, str]], options: dict[str, Any]) -> dict[str, Any]:
        ...


class LLMRequirementParser:
    def __init__(self, client: OllamaLikeClient | None = None, model: str = "qwen3:4b"):
        self.client = client
        self.model = model

    def parse(self, request: str) -> BusinessRequirement | None:
        client = self.client or _load_ollama_client()
        if client is None:
            return None
        try:
            response = client.chat(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Extract a business search request into strict JSON only. "
                            "Return exactly this schema: "
                            "{\"objective\": string, \"entity_type\": \"supplier\"|\"professional\"|\"business\"|\"opportunity\", "
                            "\"hard_constraints\": {\"locations\": string[], \"certifications\": string[], "
                            "\"minimum_capacity\": integer|null, \"maximum_delivery_days\": integer|null, "
                            "\"product_terms\": string[], \"skill_terms\": string[]}, "
                            "\"preferences\": object, \"requested_results\": integer}. "
                            "hard_constraints must be an object, not a list. requested_results must be an integer. "
                            "Never invent dataset records. South India means Karnataka, Tamil Nadu, Kerala, "
                            "Andhra Pradesh and Telangana. Use food_grade for food-grade certification. /no_think"
                        ),
                    },
                    {"role": "user", "content": request},
                ],
                options={"temperature": 0, "num_predict": 350},
            )
            content = response["message"]["content"]
            payload = _extract_json_object(content)
            return _requirement_from_payload(payload, request)
        except Exception:
            return None


def _load_ollama_client() -> OllamaLikeClient | None:
    return OllamaHTTPClient()


class OllamaHTTPClient:
    def __init__(self, base_url: str = "http://127.0.0.1:11434"):
        self.base_url = base_url.rstrip("/")

    def chat(self, model: str, messages: list[dict[str, str]], options: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "options": options,
                "stream": False,
                "format": "json",
                "think": False,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=240) as response:
            return json.loads(response.read().decode("utf-8"))


def _extract_json_object(content: str) -> dict[str, Any]:
    start = content.find("{")
    end = content.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("LLM response did not contain a JSON object")
    parsed = json.loads(content[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM response JSON was not an object")
    return parsed


def _requirement_from_payload(payload: dict[str, Any], request: str) -> BusinessRequirement:
    hard_constraints = payload.get("hard_constraints") or {}
    preferences = payload.get("preferences") or {}
    hard_constraints = payload.get("hard_constraints") or {}
    preferences = payload.get("preferences") or {}
    if not isinstance(hard_constraints, dict):
        raise ValueError("hard_constraints must be an object")
    if not isinstance(preferences, dict):
        raise ValueError("preferences must be an object")
    entity_type = str(payload.get("entity_type") or "supplier").lower().rstrip("s")
    if entity_type == "supplier":
        product_terms = list(hard_constraints.get("product_terms") or [])
        product_terms.extend(hard_constraints.pop("skill_terms", []) or [])
        if product_terms:
            hard_constraints["product_terms"] = product_terms
    elif entity_type == "professional":
        skill_terms = list(hard_constraints.get("skill_terms") or [])
        skill_terms.extend(hard_constraints.pop("product_terms", []) or [])
        if skill_terms:
            hard_constraints["skill_terms"] = skill_terms
    requested_results = int(payload.get("requested_results") or 3)
    return BusinessRequirement(
        objective=str(payload.get("objective") or f"Find {entity_type}s"),
        entity_type=entity_type,
        hard_constraints=hard_constraints,
        preferences=preferences,
        requested_results=requested_results,
        raw_request=request,
    )
