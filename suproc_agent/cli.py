from __future__ import annotations

import argparse
import json

from suproc_agent.agent import SuprocAgent
from suproc_agent.dataset import load_dataset
from suproc_agent.llm import LLMRequirementParser


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Suproc matching agent.")
    parser.add_argument("request", help="Natural-language business request")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Use Ollama/Qwen to parse the request, then keep tools and validation deterministic",
    )
    parser.add_argument("--model", default="qwen3:4b", help="Ollama model name for --use-llm")
    args = parser.parse_args()

    requirement_parser = LLMRequirementParser(model=args.model) if args.use_llm else None
    response = SuprocAgent(load_dataset(), requirement_parser=requirement_parser).run(args.request)
    payload = response.to_dict()
    if args.json:
        print(json.dumps(payload, indent=2))
        return

    print("Interpreted requirement:")
    print(json.dumps(payload["interpreted_business_requirement"], indent=2))
    print("\nPlan followed:")
    for step in payload["plan_followed"]:
        print(f"- {step}")
    print("\nRecommended matches:")
    for match in payload["recommended_matches"]:
        print(f"- {match['entity_id']} {match['name']} score={match['score']['total']}")
        for evidence in match["evidence"]:
            print(f"  evidence: {evidence}")
    print(f"\nValidation: {payload['validation_status']}")
    print(f"Next action: {payload['recommended_next_action']}")
    print(f"Status: {payload['status']}")


if __name__ == "__main__":
    main()
