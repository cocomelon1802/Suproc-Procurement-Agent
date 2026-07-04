# Suproc Agent Submission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local, demo-ready Suproc-style agentic search, matching, validation, and approval-gated response system.

**Architecture:** A Python CLI wraps a deterministic agent pipeline: parse request, plan, call local dataset tools, score matches, validate claims, correct failed recommendations, and produce a structured final response. The system keeps model behavior optional so the submission works locally without requiring Ollama during evaluation.

**Tech Stack:** Python 3.11+, JSON dataset, dataclasses, argparse, pytest.

---

## File Structure

- `suproc_agent/models.py`: typed dataclasses for requirements, entities, matches, validation, and final responses.
- `suproc_agent/dataset.py`: JSON loading helpers.
- `suproc_agent/tools.py`: tool functions required by the brief plus score calculation and outreach drafting.
- `suproc_agent/agent.py`: orchestration, parsing heuristics, correction loop, and final output assembly.
- `suproc_agent/cli.py`: command-line entrypoint.
- `data/suproc_dataset.json`: synthetic dataset with valid, incomplete, duplicate, unavailable, and prompt-injection records.
- `tests/test_agent.py`: evaluation coverage for required scenarios.
- `README.md`: install, run, architecture, tests, model notes, limitations, and demo instructions.
- `examples/`: captured output traces.

## Tasks

### Task 1: Evaluation Tests

**Files:**
- Create: `ADD/tests/test_agent.py`

- [ ] Write tests for normal matching, no matches, conflicting requirements, missing request info, missing dataset info, ambiguous location, duplicate records, invalid entities, validation correction, prompt injection, human approval, and validation-rule refusal.
- [ ] Run `cd ADD && python3 -m pytest -q`; expect import failures before implementation.

### Task 2: Data And Models

**Files:**
- Create: `ADD/suproc_agent/models.py`
- Create: `ADD/suproc_agent/dataset.py`
- Create: `ADD/data/suproc_dataset.json`

- [ ] Implement dataclasses and a dataset loader.
- [ ] Add at least 30 business or supplier records, 15 professional records, and 10 opportunity/project/bounty records.
- [ ] Include incomplete, ambiguous, conflicting, duplicate, unavailable, and prompt-injection examples.
- [ ] Run tests; expect behavior failures until tools and agent exist.

### Task 3: Tools

**Files:**
- Create: `ADD/suproc_agent/tools.py`

- [ ] Implement `search_entities`, `get_entity_details`, `filter_by_constraints`, `validate_recommendations`, `calculate_match_score`, and `draft_outreach`.
- [ ] Make every factual claim traceable to dataset fields.
- [ ] Run tests; expect agent orchestration failures until `agent.py` exists.

### Task 4: Agent And CLI

**Files:**
- Create: `ADD/suproc_agent/agent.py`
- Create: `ADD/suproc_agent/cli.py`
- Create: `ADD/suproc_agent/__init__.py`

- [ ] Implement deterministic request parsing for the assignment scenarios.
- [ ] Add execution planning, tool calls, ranking, validation, three-attempt correction, and approval gating.
- [ ] Expose CLI JSON and human-readable output modes.
- [ ] Run tests until green.

### Task 5: Documentation And Traces

**Files:**
- Create: `ADD/README.md`
- Create: `ADD/examples/normal_request_output.json`
- Create: `ADD/examples/no_match_output.json`

- [ ] Document setup, execution, architecture, tool definitions, validation logic, pass rate, limitations, and demo video talking points.
- [ ] Generate example traces using the CLI.
- [ ] Run final verification: `cd ADD && python3 -m pytest -q` and at least one CLI command.

## Self-Review

- Spec coverage: all assignment deliverables except an actual uploaded video are covered; README includes a demo script for recording.
- Placeholder scan: no TBD/TODO placeholders remain.
- Scope check: this is one small CLI submission with local data and tests, suitable for a single implementation pass.
