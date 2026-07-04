# Suproc AI Engineering Assignment

This repository contains a local, demo-ready implementation of the Suproc final round assignment: an agentic search, matching and verification system over a synthetic Suproc-style dataset.

## What It Does

The agent accepts a natural-language business request, converts it into structured requirements, creates an execution plan, searches a local dataset through explicit tools, ranks grounded matches, validates every recommendation, corrects invalid recommendations, drafts the next action, and waits for human approval before any consequential action.

No production Suproc data is used.

## Requirements

- Python 3.11 or later
- `pytest` for tests
- Optional but recommended by the assignment: Ollama with `qwen3:4b` or `qwen3:1.7b`

The submitted implementation supports an Ollama/Qwen parsing layer. Search, filtering, scoring, validation and correction remain deterministic so the model cannot invent records.

## Model used 
- qwen3:4b
- qwen3:1.7b

## Install And Run

From this folder:

```bash
python3 -m pip install --user --break-system-packages pytest
python3 -m pytest -q
```

Run the normal assignment-style request:

```bash
python3 -m suproc_agent.cli "We are a sustainable food-packaging startup based in Bengaluru. We need three suppliers from South India that can provide food-grade biodegradable containers, support an initial order of 10,000 units and deliver within 30 days. Explain why each supplier is suitable, identify any missing information and prepare an outreach message." --json
```

Run with the recommended local LLM parser. This uses Ollama's local HTTP API, so no separate Python `ollama` package is required:

```bash
ollama pull qwen3:4b
python3 -m suproc_agent.cli "We are a sustainable food-packaging startup based in Bengaluru. We need three suppliers from South India that can provide food-grade biodegradable containers, support an initial order of 10,000 units and deliver within 30 days. Explain why each supplier is suitable, identify any missing information and prepare an outreach message." --use-llm --model qwen3:4b --json
```

Lower-resource option:

```bash
ollama pull qwen3:1.7b
python3 -m suproc_agent.cli "Find three South India suppliers for food-grade biodegradable containers, 10000 units, delivery within 30 days." --use-llm --model qwen3:1.7b --json
```

If Ollama or the requested model is unavailable, the agent can still run without `--use-llm` using its deterministic parser.

### No-Sudo Local Ollama Setup

If you cannot install Ollama system-wide, install it inside this project folder:

```bash
mkdir -p .local/ollama
curl --fail --location https://ollama.com/download/ollama-linux-amd64.tar.zst \
  | zstd -d \
  | tar -xf - -C .local/ollama
```

Start the local Ollama server in one terminal:

```bash
cd /path/to/ADD
OLLAMA_MODELS=$PWD/.local/ollama-models \
OLLAMA_HOST=127.0.0.1:11434 \
.local/ollama/bin/ollama serve
```

In another terminal, pull the smaller recommended model and run the LLM-backed agent:

```bash
cd /path/to/ADD
OLLAMA_MODELS=$PWD/.local/ollama-models \
OLLAMA_HOST=127.0.0.1:11434 \
.local/ollama/bin/ollama pull qwen3:1.7b

python3 -m suproc_agent.cli "Need three South India suppliers for food-grade biodegradable containers, 10000 units, delivery within 30 days." --use-llm --model qwen3:1.7b --json
```

On the test machine, `qwen3:1.7b` downloaded about a 1.4 GB model blob and ran on CPU. The adapter sends `think: false` to Ollama so Qwen3 returns JSON content instead of spending the response budget on hidden reasoning.

Run a no-match request:

```bash
python3 -m suproc_agent.cli "Find four suppliers in South India for sterile titanium medical implants with ISO 13485 certification, capacity of 50000 units and delivery within 7 days." --json
```

## Architecture

- `suproc_agent/agent.py`: orchestration layer. It interprets the request, creates a plan, calls tools, runs validation, applies up to three correction attempts, and produces the final response.
- `suproc_agent/llm.py`: optional Ollama/Qwen requirement parser that returns structured JSON for the deterministic agent pipeline.
- `suproc_agent/tools.py`: deterministic tools required by the assignment: `search_entities`, `get_entity_details`, `filter_by_constraints`, `validate_recommendations`, plus scoring and outreach drafting.
- `suproc_agent/models.py`: typed dataclasses for requirements, plans, scores, matches, validation, and final responses.
- `suproc_agent/dataset.py`: local JSON dataset loader.
- `data/suproc_dataset.json`: synthetic Suproc-style records.
- `tests/test_agent.py`: repeatable evaluation cases.

The model-facing portion is deliberately separated from tool behavior. Qwen may help convert natural language into structured requirements, but retrieval, scoring, factual checks and validation are deterministic so the agent cannot invent records.

## Dataset

The synthetic dataset includes:

- 30 supplier records
- 15 professional records
- 10 opportunities/projects/bounties
- 5 business records
- Locations, certifications, capacities, deadlines, capabilities, ratings and previous interactions
- Incomplete records, duplicate listings, unavailable records, ambiguous records and a prompt-injection string inside a dataset note

## Scoring

Each recommendation receives a transparent 100-point score:

- Product or skill relevance: 30
- Location suitability: 20
- Hard-constraint compliance: 25
- Availability or capacity: 15
- Reputation: 10

The final output includes a breakdown and evidence lines drawn from dataset fields.

## Validation And Correction

`validate_recommendations` checks that:

- Every recommendation exists in the dataset
- Hard constraints are satisfied
- Factual claims are supported by dataset fields
- Duplicate recommendations are removed
- Scores are calculated consistently
- Missing information is not presented as fact
- The correct entity type was selected
- Human approval is required before consequential action

If validation fails, the agent receives the exact issue, removes invalid recommendations, searches for replacements, and retries up to three times. If no valid result remains, it says so clearly.

## Evaluation Coverage

The automated suite currently has 16 tests covering:

- Normal request with several valid matches
- No record satisfying all hard constraints
- Conflicting user requirements
- Missing information in the request
- Missing information in the dataset
- Ambiguous South India location expansion
- Duplicate record handling
- Invalid or unavailable entity validation
- Initial validation failure and correction
- Prompt-injection text inside a dataset record
- Human approval gating
- User request to ignore validation rules
- Required search/detail tool behavior
- Valid Ollama/Qwen structured parser output
- Invalid model output fallback behavior
- Agent execution using the LLM parser contract

Latest local result:

```text
16 passed
```

## Example Outputs

See:

- `examples/normal_request_output.json`
- `examples/no_match_output.json`


## Known Limitations

- The deterministic parser is tuned for assignment scenarios rather than a full natural-language parser.
- Ollama/Qwen integration is optional at runtime because evaluators may not have the model downloaded; deterministic parsing remains available as a fallback.
- Local CPU inference with `qwen3:1.7b` can take 25-45 seconds per parse on slower machines.
- The CLI prepares outreach text but intentionally does not send messages or mutate external systems.
- The dataset is synthetic and small compared with a real business network.
