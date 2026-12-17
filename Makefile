# ADK evals for the multi-agent-loop agents (researcher, judge, content builder).
# The agents are not copied: they load from a sibling multi-agent-loop checkout.

AGENTS_DIR ?= $(abspath ../multi-agent-loop/codelab-complete/agents)
REPO_URL   := https://github.com/xbill9/multi-agent-loop

# Model backend for the agents and the rubric judge.
#   vertex (default): Vertex AI with application default credentials.
#   gemini: the Gemini API with a key read from GEMINI_KEY_FILE.
BACKEND         ?= vertex
GEMINI_KEY_FILE ?= $(HOME)/gemini.key
# Runs per case (ADK --num_runs); pass rates come with a 95% Wilson interval.
NUM_RUNS        ?= 1

export AGENTS_DIR
export PYTHONPATH := $(CURDIR)$(if $(PYTHONPATH),:$(PYTHONPATH))
ifeq ($(BACKEND),gemini)
EVAL_ENV = GOOGLE_GENAI_USE_VERTEXAI=false GOOGLE_API_KEY="$$(tr -d '[:space:]' < $(GEMINI_KEY_FILE) | sed 's/^.*=//')"
else
EVAL_ENV = GOOGLE_GENAI_USE_VERTEXAI=true GOOGLE_CLOUD_LOCATION=global \
	GOOGLE_CLOUD_PROJECT="$${GOOGLE_CLOUD_PROJECT:-$$(gcloud config get-value project 2>/dev/null)}"
endif

.PHONY: all help agents install lint test check eval eval-researcher eval-judge eval-content eval-coffee-ab eval-shallow eval-shallow-loop clean

all: help

help:
	@echo "make agents           clone multi-agent-loop next to this repo if AGENTS_DIR is missing"
	@echo "make install          pip install google-adk[eval] and a2a-sdk[http-server] into python3"
	@echo "make lint             ruff"
	@echo "make test             offline: evalsets parse as ADK EvalSets, scorer unit tests"
	@echo "make check            lint and test"
	@echo "make eval             live: all three evalsets, results in results/<timestamp>/"
	@echo "make eval-researcher  live: researcher only (also eval-judge, eval-content)"
	@echo "make eval-coffee-ab   live: judge on the coffee findings with and without three topics"
	@echo "make eval-shallow     live: judge on the Nova researcher's own research, labeled by Sonnet 4.6"
	@echo "make eval-shallow-loop live: the same research in the Strands loop's wording"
	@echo "make clean            remove __pycache__ and .ruff_cache"
	@echo ""
	@echo "BACKEND=vertex (default, ADC) or BACKEND=gemini (key in GEMINI_KEY_FILE)"
	@echo "NUM_RUNS=20 runs every case 20 times and reports k of N with a 95% CI"
	@echo "AGENTS_DIR=$(AGENTS_DIR)"

agents:
	@if [ -f "$(AGENTS_DIR)/judge/agent.py" ]; then echo "agents at $(AGENTS_DIR)"; \
	else git clone $(REPO_URL) ../multi-agent-loop && echo "cloned $(REPO_URL) to ../multi-agent-loop"; fi

install:
	python3 -m pip install "google-adk[eval]>=2.15.0" "a2a-sdk[http-server]>=1.3.1"

lint:
	ruff check .
	@echo "lint OK"

test:
	python3 -m compileall -q mal_evals agents scripts tests
	python3 scripts/validate_evalsets.py
	python3 -m unittest discover -s tests
	@echo "test OK"

check: lint test

eval: agents
	$(EVAL_ENV) python3 scripts/run_evals.py --num-runs $(NUM_RUNS)

eval-researcher: agents
	$(EVAL_ENV) python3 scripts/run_evals.py researcher --num-runs $(NUM_RUNS)

eval-judge: agents
	$(EVAL_ENV) python3 scripts/run_evals.py judge --num-runs $(NUM_RUNS)

eval-content: agents
	$(EVAL_ENV) python3 scripts/run_evals.py content_builder --num-runs $(NUM_RUNS)

eval-coffee-ab: agents
	$(EVAL_ENV) python3 scripts/run_evals.py judge_coffee_ab --num-runs $(NUM_RUNS)

eval-shallow: agents
	$(EVAL_ENV) python3 scripts/run_evals.py judge_shallow --num-runs $(NUM_RUNS)

eval-shallow-loop: agents
	$(EVAL_ENV) python3 scripts/run_evals.py judge_shallow_loop --num-runs $(NUM_RUNS)

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .ruff_cache
