# MAS Reliability Observatory

### Catching silent failures in multi-agent AI systems before they reach the answer

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![Tests](https://img.shields.io/badge/pytest-227%20tests-informational)
![License](https://img.shields.io/badge/license-MIT-green)

---

## The problem in one minute

Imagine a relay race where each runner passes a baton to the next. If one runner quietly swaps the baton for a fake one, nobody notices until the finish line, and by then the race is lost.

Multi-agent AI systems work the same way. A **Planner** hands a plan to an **Evidence** agent, which hands findings to a **Critical** agent, which hands a verdict to the final answer. If any handoff is corrupted along the way (a missing field, an invented citation, a claim flipped to its opposite), every agent after it trusts the bad input. The final answer still sounds confident. It is simply wrong, and nothing flagged it.

**MAS Reliability Observatory** is a research project that tackles this directly. It builds a small scientific-claim verification system, then deliberately breaks its handoffs, and measures how well different safety layers **detect** the damage, **trace** it to the agent that caused it, and **recover** or safely **abstain**.

---

## What it does

| Capability | What it means in plain terms |
|---|---|
| **Fault injection** | Corrupts a handoff on purpose, in 7 controlled and repeatable ways, so failures can be studied instead of waited for |
| **Sequential validation** | Checks each handoff as it happens: is the format right, is the context intact, does it still match the original question, does the cited source really support the claim |
| **Peer consistency** | A second, independent opinion. It compares what the Evidence agent and the Critical agent each concluded, using embeddings and natural language inference (NLI), and flags contradictions |
| **Safety guard** | Looks at both checks and decides: `ALLOW` the result, `RECOVER` by re-running from a safe state, or `ABSTAIN` rather than guess |
| **Monitoring and attribution** | Records a full trace of every run and points to the agent and handoff where things first went wrong |
| **Evaluation harness** | Runs controlled experiments with an LLM-as-a-judge, confidence intervals, and significance tests |
| **Live dashboard** | A web interface that shows each stage of the pipeline as it happens |

The system runs **fully offline** by default using a deterministic Mock LLM, so you can try everything without an API key. Gemini and Grok are supported as optional providers.

---

## How a single run flows

```
   Question
      │
      ▼
   Planner ──► Retriever (5,183 SciFact abstracts)
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
   Evidence Agent       Critical Agent
          └─────────┬─────────┘
                    ▼
          ┌───────────────────┐
          │  Fault Injection  │   (optional: corrupt a handoff on purpose)
          └─────────┬─────────┘
                    ▼
     ┌──────────────┴──────────────┐
     ▼                             ▼
 Sequential Validator      Peer Consistency (NLI)
     └──────────────┬──────────────┘
                    ▼
              Safety Guard
        ALLOW  │  RECOVER  │  ABSTAIN
                    ▼
        Synthesis ► Final Report
                    ▼
     Monitoring · Attribution · Judge
```

### Fault types

`drop_field` · `contradict_claim` · `wrong_source` · `fabricated_citation` · `fabricated_detail` · `truncate_context` · `semantic_drift`

Each can be applied at one of 3 handoff locations and at 3 severity levels.

### Experimental conditions

| Condition | Checks enabled |
|---|---|
| `A_baseline` | None. This is the control group |
| `B_sequential_only` | Sequential validator only |
| `C_proposed` | Sequential validator + peer consistency + guard |
| `D_peer_only` | Peer consistency only |

Comparing these conditions shows what each safety layer actually contributes.

---

## Project layout

```
mas-reliability-capstone/
├── agents/              Planner, Evidence and Critical agents
├── pipeline.py          Orchestrates a full run
├── retrieval/           Dense retrieval over SciFact
├── fault_injection/     The seven fault operators
├── validation/          Sequential validator
├── peer_consistency/    Embedding + NLI disagreement check
├── guard/               ALLOW / RECOVER / ABSTAIN logic
├── monitoring/          Traces, attribution, latency
├── evaluation/          Harness, LLM judge, judge reliability
├── llm/                 Mock, Gemini and Grok adapters
├── api/                 FastAPI REST + WebSocket backend
├── frontend/            React + TypeScript + Tailwind dashboard
├── tests/               Pytest suite
├── results/             Final metrics and summaries
├── docs/                Architecture and evaluation reports
└── scripts/             Helper scripts
```

---

## Quick start

**You need:** Python 3.10+ and Node.js 18+. A GPU is optional.

### 1. Start the backend

```bash
git clone https://github.com/Tejaswinikanaparthi/mas-reliability-capstone.git
cd mas-reliability-capstone

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows: copy .env.example .env
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

The default settings use the offline Mock LLM, so no API key is needed. The first run downloads the embedding and NLI models from Hugging Face, which needs an internet connection once.

### 2. Start the dashboard (in a second terminal)

```bash
cd frontend
npm install
npm run dev
```

Then open **http://localhost:5173**.

### 3. Handy addresses

| Address | Purpose |
|---|---|
| `http://127.0.0.1:8000/api/docs` | Interactive API documentation |
| `http://127.0.0.1:8000/api/health` | Health check |
| `ws://127.0.0.1:8000/api/ws/run` | Live pipeline stream |

### Using a real LLM (optional)

In `.env`, set `DEFAULT_PROVIDER=gemini` (or `grok`) and add the matching API key. Keep `.env` private and never commit it.

### Run from the command line

```bash
python pipeline.py
```

---

## Results

Evaluated on SciFact claims. Brackets show 95% Wilson confidence intervals.

| Metric | A: Baseline | B: Sequential only | C: Full system |
|---|:---:|:---:|:---:|
| Fault detection rate | 0.0% [0.0, 1.8] | 94.1% [90.0, 96.6] | 94.1% [90.0, 96.6] |
| Recovery rate | n/a | 100.0% | 87.0% [81.5, 91.0] |
| Abstention rate | 0.0% | 0.0% | 12.2% [8.4, 17.5] |
| Final task accuracy | 33.3% | 41.2% [34.5, 48.3] | 41.4% [34.6, 48.5] |
| Median latency | 0.046 s | 0.367 s | 0.450 s |

**What this shows:** without any checks, the system detects none of the injected faults. With validation, it catches about 94%, and the improvement over baseline is statistically significant (McNemar exact test, p < 0.0001, n = 192). The full tables are in [`results/FINAL_RESULTS.md`](results/FINAL_RESULTS.md).

### Honest limitations

A good research result states its weak spots, so here they are:

- **The full system (C) does not beat sequential-only (B) on aggregate detection or accuracy.** Peer consistency helps on specific fault types such as `contradict_claim`, but the headline numbers are equal.
- **The clean-run false-positive rate is high.** The results file reports 100% for B and C, meaning the validators also flag runs that had no fault.
- **Absolute task accuracy is about 41%.** The gain over baseline is modest and the confidence intervals are wide.
- **Results come from the deterministic Mock LLM** unless stated otherwise. Behavior with Gemini or Grok may differ.

---

## Testing

```bash
python -m pytest tests -q              # backend test suite
python verify_e2e_scenarios.py         # end-to-end scenarios
cd frontend && npm test && npm run build
```

Peer-consistency and retrieval tests need `torch` and `sentence-transformers`, both listed in `requirements.txt`.

To run the complete evaluation suite (this takes a while):

```bash
python run_final_evaluation_suite.py
```

---

## Sharing the app online (optional)

`start_online.bat` and `scripts/start_public_online.ps1` expose the backend through a Cloudflare Tunnel. Install `cloudflared` first from the [Cloudflare downloads page](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).

---

## Documentation

- [System architecture](docs/FINAL_SYSTEM_ARCHITECTURE.md)
- [Integration report](docs/FINAL_INTEGRATION_REPORT.md)
- [Phase 3 evaluation report](docs/PHASE3_EVALUATION_REPORT.md)
- [Monitoring and attribution](docs/MEMBER2_MONITORING_AND_ATTRIBUTION.md)
- [Semantic validation](docs/MEMBER4_SEMANTIC_VALIDATION.md)
- [Judge rubric](evaluation/judge_rubric.md)

---

## Built with

Python · FastAPI · Pydantic · PyTorch · sentence-transformers · scikit-learn · React · TypeScript · Vite · Tailwind CSS

---

## Team

| Name | Contribution |
|---|---|
| Kanaparthi Tejaswini | Runtime monitoring and failure attribution |
| Karthika | Fault injection and evaluation harness |
| Mahek | LLM-as-a-judge and meta-reliability |
| Lokesh | Semantic validation and peer consistency |

---

## Dataset and credits

Built on [SciFact](https://github.com/allenai/scifact) (Wadden et al., 2020). Please cite the original authors if you reuse the data.

## License

Released under the MIT License. See [LICENSE](LICENSE).
