# IncidentRelay — never solve the same incident twice

An original AI-assisted ContextCon competition prototype for IT support / incident triage. Two independently identified responders look for previously verified resolution evidence in a shared Meko datapack. A separate verified-runbook writer records human-approved synthetic resolutions. A guardrail permits only proposals backed by the exact approved evidence; uncertain incidents are escalated. No production data, credentials, commands, or live operations.

## Status

Verified against Meko 1.20261215.0 (local open-source edition) on Apple Silicon, using the real Streamable HTTP MCP interface. A writer stored reviewed synthetic fixes, and a separate reader retrieved them across sessions. The local edition uses its SQLite/vector backend; a Meko Cloud datapack is also supported by the same client adapter. We have not claimed cloud-hosted YugabyteDB measurements.

The first 40-case developer pilot (Qwen2.5 1.5B Q4_K_M) recorded 40 Meko turns and 80 actual model calls: overall accuracy 12/40 full-context vs 28/40 Meko, 38,542 vs 16,440 total tokens, 57.3% lower. Repeat incidents specifically achieved 6/24 vs 24/24 (23,079 vs 4,115 tokens). The pilot exposed unsafe false positives on unclear tickets (Meko 0/4 correct escalations); we retained this result and added independent conservative evidence validation.

Second-phase validation uses a new empty datapack, Qwen3 4B, the revised guard, 12 initial warm-up cases, 24 freshly phrased repeats and 8 new uncertain cases. The dashboard reports only measured records; no production operation is performed.

### Measured validation results

| Metric | Full context | Meko |
|---|---:|---:|
| All decisions | 42/44 (95.5%) | 42/44 (95.5%) |
| Repeat decisions | 23/24 | 23/24 |
| Unknown tickets correctly escalated | 7/8 | 7/8 |
| Total measured prompt + generated tokens | 42,821 | 17,540 |
| Average end-to-end latency | 2949.4 ms | 1707.8 ms |

**At equal overall accuracy (42/44 or 95.45%), Meko mode used 59.04% fewer model tokens and had 42.10% lower average elapsed time.** On the 24 repeat incidents, tokens were 23,317 vs 4,353 (81.33% lower). 44 actual Meko trace turns were recorded. Raw files are preserved in results; this is synthetic workload evidence, not a production guarantee.

Two known validation errors remained in each mode: an overly strict wording check for a scan of the whole table (V15), and negated diagnostic evidence incorrectly treated as positive (V40). The final code includes a minimal guard correction and separately recorded targeted regression (4/4 correct across both modes), not a retroactive change to the original 44-case metrics. A final real demo of V17 retrieved F05, used 184 model tokens, took approximately 1.18 seconds and returned an advisory-only proposal. Ten unit tests pass.


## Quickstart

Requires Python 3.10+ and a genuinely authorized Meko instance (free cloud plan or local open-source Meko; use a dedicated empty datapack). Install requirements inside a venv:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Run a local OpenAI-compatible model with your own existing free inference engine, for example Ollama with its Apache-2.0 Qwen2.5 1.5B Instruct model. Do not use a paid endpoint. Remote model use is disabled unless explicitly enabled.

```sh
export IR_MODEL_URL=http://127.0.0.1:11434/v1
export IR_MODEL=qwen2.5:1.5b
export MEKO_URL=https://mcp.mekodata.ai/mcp
export MEKO_DATAPACK_ID='<dedicated empty synthetic datapack ID>'
# Set MEKO_TOKEN privately using your local secret store or terminal.
# Never copy an access token into source, public records, chat or demo footage.
python -m incidentrelay.benchmark --cold-start --suite validation
python -m incidentrelay.report
```

Open `web/index.html` in a browser. The report uses only actual benchmark records and explicitly labels when they are absent or incomplete. Use a brand-new datapack for each cold-start benchmark; `--seed` is a distinct warm-memory run that adds all reviewed fixture references before the benchmark; `--warm` uses an already populated fixture datapack. Existing memories are not deleted or modified.

## Method

- Corpus: 12 original synthetic incident families, 12 initial warm-up cases, two repeat waves, and 8 new insufficient-evidence cases in the validation suite (44 total). The 40-case pilot has its own preserved results.
- Two paired modes on identical inputs and model settings: full approved reference context versus top-3 Meko memory search, scoped to the ticket's system and exact verified fixture text. If the Meko search finds no suitable evidence, fall back to the approved reference corpus; actual tool failures abort rather than masquerading as missing data.
- Cold run inserts the reviewed synthetic resolution only after each initial incident. Ground truth is used in offline scoring and the simulation of operator approval, never in model prompts.
- Paired order alternates to reduce order bias. Measure exact correct decision (expected fix ID or escalation), actual model-reported prompt/completion tokens, retrieval time, end-to-end latency, and tool step counts. Report each phase independently.
- A guardrail rejects a fix omitted from the supplied approved reference context, and independently checks required observable diagnostic signals before making a proposal. It is **not** a production diagnostic or execution engine.
- First-time model outputs are not automatically saved as trusted memory. The fixture references are deliberately pre-reviewed simulation data. No real operations occur.

## Local open-source Meko and CLI inference

Use the official local Meko release from [YugabyteDB](https://github.com/yugabyte/meko/releases); validate the publisher checksum. In a dedicated directory, set the Meko data directory, enable the file-only token store for isolated macOS testing, disable telemetry, and keep the web server on loopback. Never connect the global agent configuration.

```toml
# In the dedicated data directory's config.toml:
[call_home]
enabled = false
[web]
access = "local"
[secrets]
store = "file"
```

```sh
# Terminal A, use an independently extracted official Meko binary.
MEKO_HOME="$PWD/.state/meko" MEKO_SECRETS=file /path/to/meko serve --data-dir "$PWD/.state/meko" --port 17777

# Terminal B, same workspace. Configure a NEW dedicated datapack ID.
export MEKO_URL=http://127.0.0.1:17777/mcp
export MEKO_TOKEN="$(cat .state/meko/client.token)"
export MEKO_DATAPACK_ID='<new dedicated datapack ID>'
export IR_LLAMA_BIN='/path/to/llama-completion'
export IR_LLAMA_MODEL_PATH='/path/to/Qwen3-4B-Q4_K_M.gguf'
python -m incidentrelay.benchmark --cold-start --suite validation --output results/validation.json
python -m incidentrelay.report --input results/validation.json
python -m incidentrelay.demo --ticket V17
```

Stop the foreground Meko service with Ctrl+C at the end. CLI inference does not need a persistent model server. The public code includes no tokens, private documents, local dependency archives, or actual customer data.

## Dependencies and references
- [ContextCon rules and challenge briefs](https://www.hackerearth.com/lp/challenges/contextcon)
- [Meko MCP tools](https://docs.mekodata.ai/reference/mcp-server/) and [local open-source Meko](https://github.com/yugabyte/meko), Apache 2.0.
- [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), Apache 2.0; model not bundled.
- [Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), Apache 2.0; model not bundled.
- [llama.cpp](https://github.com/ggml-org/llama.cpp), MIT license; not bundled.
- Python MCP SDK; HTTPX.
- AI assistance: ChatGPT/Codex used for architecture, source generation and tests. Review and actual entrant contributions should be described accurately in submission. No claimed awards.

## Demonstration

[Download the 96-second English demo](media/incidentrelay-contextcon-demo.mp4). The video replays the measured results and a recorded real CLI run; it does not claim a live production deployment.
