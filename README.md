# Simple Agentic Workflow (FastAPI + Claude tool use)

A minimal example of an **agentic workflow**: an API endpoint that hands a
user's request to Claude, lets Claude decide when to call tools (calculator,
clock, knowledge-base search), executes those tools locally, feeds the
results back, and loops until Claude produces a final answer.

## How it works

```
Client
  │  POST /run {"message": "..."}
  ▼
FastAPI (app/main.py)
  │
  ▼
Agent.run() (app/agent.py)
  │
  ├─▶ Claude decides: answer directly, OR call a tool
  │        │
  │        ├─ tool_use ──▶ execute Python function (app/tools.py)
  │        │                        │
  │        └────── tool_result ◀────┘
  │        (loop back to Claude with the result)
  │
  ▼
Final text answer + step-by-step trace returned to client
```

This is the standard **ReAct-style tool-use loop**: reason → act (call a
tool) → observe (tool result) → repeat → final answer.

## Project layout

```
agentic_workflow/
├── app/
│   ├── main.py     # FastAPI routes
│   ├── agent.py    # The agent loop (calls Claude + dispatches tools)
│   ├── tools.py     # Tool implementations + their schemas
│   └── __init__.py
├── requirements.txt
└── README.md
```

## Setup

```bash
cd agentic_workflow
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export ANTHROPIC_API_KEY="sk-ant-..."   # Windows: set ANTHROPIC_API_KEY=...
```

## Run

```bash
uvicorn app.main:app --reload
```

The API is now at `http://localhost:8000`. Interactive docs (Swagger UI) at
`http://localhost:8000/docs`.

## Try it

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d '{"message": "What is 42 * 17, and what is your refund policy?"}'
```

Example response (abridged):

```json
{
  "final_answer": "42 * 17 = 714. Our refund policy allows returns within 30 days...",
  "steps": [
    {"type": "tool_call", "tool_name": "calculator", "content": {"expression": "42 * 17"}},
    {"type": "tool_result", "tool_name": "calculator", "content": "714"},
    {"type": "tool_call", "tool_name": "search_knowledge_base", "content": {"query": "refund policy"}},
    {"type": "tool_result", "tool_name": "search_knowledge_base", "content": "- refund policy: ..."},
    {"type": "final_answer", "content": "42 * 17 = 714. Our refund policy allows returns within 30 days..."}
  ]
}
```

The `steps` array is included so you can see exactly what the agent did —
useful for debugging or displaying reasoning in a UI.

## Extending it

- **Add a tool**: write a function in `app/tools.py`, add its JSON-schema
  entry to `TOOL_SCHEMAS`, and register it in `TOOL_FUNCTIONS`. No other
  code changes needed — the agent loop dispatches by name automatically.
- **Change the model**: edit `MODEL_NAME` in `app/agent.py`.
- **Persist conversations**: currently each `/run` call is stateless (fresh
  history each time). To support multi-turn sessions, store `messages` per
  session ID (e.g. in Redis or a DB) and pass the prior history into
  `Agent.run`.
- **Streaming**: swap `client.messages.create` for `client.messages.stream`
  and adapt `main.py` to return a `StreamingResponse` if you want
  token-by-token output.

## Notes

- The calculator uses a restricted AST evaluator instead of `eval()`, so it
  can't execute arbitrary code.
- The "knowledge base" is a tiny in-memory dict, standing in for what would
  typically be a real search/RAG/database lookup.
- `max_iterations` guards against infinite tool-calling loops; it's
  configurable per-request via the `max_iterations` field in the POST body.