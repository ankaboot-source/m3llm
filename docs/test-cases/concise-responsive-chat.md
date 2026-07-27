# Test Cases — Concise & Responsive Chat (issue #218)

Closes #218.

## Goal

m3llm overthinks at conversation start, spawns one sub-agent per discipline for
broad requests (e.g. « synthèse du programme par matière sous forme de fiche »),
and gives long answers. Fix: answer quickly and concisely; prefer shorter
answers; details emerge from the conversation, not from answer length.

## Unit tests (`plugins/tools/sub_agent/test_unit.py`)

Static tests — load `config/SYSTEM_PROMPT.md` and
`plugins/tools/sub_agent/sub_agent.py` from disk and assert on text content.
No network, no OpenWebUI runtime.

| ID | Class | Assertion |
|---|---|---|
| TC-CONCISE-001 | `TestSystemPromptConcision` | `SYSTEM_PROMPT.md` contains a `CONCISION` section |
| TC-CONCISE-002 | `TestSystemPromptConcision` | Prompt tells the model to be brief at conversation start and let details emerge from follow-ups |
| TC-CONCISE-003 | `TestSystemPromptConcision` | Prompt warns against spawning one sub-agent per matière/discipline for broad requests |
| TC-CONCISE-004 | `TestSystemPromptConcision` | Prompt stays ≤120 lines (concision rules must not bloat context) |
| TC-CONCISE-005 | `TestRunSubAgentDocstring` | `run_sub_agent` docstring drops `MANDATORY`, `you MUST NOT`, `When in doubt, delegate` |
| TC-CONCISE-006 | `TestRunSubAgentDocstring` | `run_sub_agent` docstring frames delegation as optional / reserved for long tool-heavy tasks |
| TC-CONCISE-006b | `TestRunSubAgentDocstring` | `run_sub_agent` docstring STILL tells the model to delegate genuinely long tool-heavy tasks (anti over-correction guard) |
| TC-CONCISE-007 | `TestRunParallelSubAgentsDocstring` | `run_parallel_sub_agents` docstring warns against one-agent-per-discipline fan-out |
| TC-CONCISE-008 | `TestPluginSurface` | `Tools` class still exposes both `run_sub_agent` and `run_parallel_sub_agents` as async methods |

## E2E scenarios (browser, post-deploy on https://m3llm.cafe)

| ID | Query | Expected |
|---|---|---|
| TC-CONCISE-E2E-01 | « synthèse du programme par matière sous forme de fiche » (broad request) | Model answers directly in one concise response. No `Exploring sub_agent` / `run_sub_agent` tool call. No fan-out. |
| TC-CONCISE-E2E-02 | « salut » (simple greeting) | Short greeting back, no tool call, no over-analysis. |

## Run

```bash
pytest plugins/tools/sub_agent/test_unit.py -v
```