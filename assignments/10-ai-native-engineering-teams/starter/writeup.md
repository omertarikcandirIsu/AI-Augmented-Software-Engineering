# Week 10 — AI-Native Teams: Gateway, Routing & Cost Writeup

## 1. Routing & Fallback Configuration

All model calls pass through a single LiteLLM choke point (`call_model` in `gateway_app.py`) configured via environment variables (no API keys committed):

| Setting | Env Var | Default | Role |
| --- | --- | --- | --- |
| `EASY_MODEL` | `EASY_MODEL` | `ollama/llama3.2:1b` | Local, zero-cost model for simple classification (`task == "easy"`) |
| `HARD_MODEL` | `HARD_MODEL` | `gpt-4o-mini` | Stronger hosted model for reasoning/debugging (`task == "hard"`) |
| `FALLBACK_MODEL` | `FALLBACK_MODEL` | `ollama/llama3.2:1b` | Local fallback on primary error/timeout |

- **Routing rule (`route`):** `easy` -> `EASY_MODEL`, `hard` -> `HARD_MODEL`.
- **Fallback rule (`call_model`):** On any primary provider error or timeout (`timeout=60`), retries once with `FALLBACK_MODEL` using `_is_fallback=True` and `model == FALLBACK_MODEL` guards to prevent infinite loops.

---

## 2. Measurement Results (20 Runs: 10 Easy + 10 Hard)

Measured live through `gateway_app.route()` with local Ollama (`ollama/llama3.2:1b`) and `OPENAI_API_KEY` unset (which also exercised the `HARD_MODEL -> FALLBACK_MODEL` path on all 10 hard runs):

| Run | Task | Requested Model | Model Used | Fallback | Latency (s) | Cost (USD) |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 9.299 | $0.000000 |
| E02 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.064 | $0.000000 |
| E03 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.051 | $0.000000 |
| E04 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.054 | $0.000000 |
| E05 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.055 | $0.000000 |
| E06 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.040 | $0.000000 |
| E07 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.040 | $0.000000 |
| E08 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.048 | $0.000000 |
| E09 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.040 | $0.000000 |
| E10 | easy | `ollama/llama3.2:1b` | `ollama/llama3.2:1b` | False | 0.039 | $0.000000 |
| H01 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 2.517 | $0.000000 |
| H02 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.539 | $0.000000 |
| H03 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.310 | $0.000000 |
| H04 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 2.055 | $0.000000 |
| H05 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.919 | $0.000000 |
| H06 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 2.188 | $0.000000 |
| H07 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 2.731 | $0.000000 |
| H08 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.629 | $0.000000 |
| H09 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.406 | $0.000000 |
| H10 | hard | `gpt-4o-mini` | `ollama/llama3.2:1b` | True | 1.443 | $0.000000 |

- **Easy route summary:** avg `0.973s` (`0.039s–0.064s` warm after `9.299s` cold load), total cost `$0.000000`.
- **Hard route summary (via fallback):** avg `1.874s` (`1.310s–2.731s`), total cost `$0.000000`.

---

## 3. Recommended Routing Policy & Projected Savings

- **Policy:** Route all high-volume, bounded-output tasks (sentiment, tagging, simple extraction) to a local or ultra-cheap model (`ollama/llama3.2:1b` at `$0/req`, ~50ms warm latency), and reserve hosted strong models (`gpt-4o-mini` at `$0.15/$0.60` per 1M input/output tokens, or `gpt-4o` at `$2.50/$10.00` per 1M) strictly for multi-step reasoning and code/bug explanation, with local fallback on provider errors.
- **Projected savings:** In a workload that is 50% easy / 50% hard (like this 20-request split), routing easy traffic to `$0` local inference cuts API spend by **~50%** immediately; in typical production apps where 80% of calls are classification/routing/formatting, task-aware routing reduces total model spend by **~80%** compared to sending every request to the strong model, while also cutting warm latency on easy tasks to ~50ms.

---

## 4. What I Learned

Treating model calls as team infrastructure—behind a single gateway like LiteLLM—decouples application logic from individual model vendors and makes routing, observability, and cost control centralized. Adding explicit fallback rules with loop guards turns provider outages or missing credentials into graceful degradation rather than application crashes. Measuring actual latency and cost per route shows that most simple tasks do not need frontier-model pricing or latency, allowing teams to reserve expensive models for genuinely hard reasoning tasks.
