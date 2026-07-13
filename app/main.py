"""
FastAPI wrapper around the Agent.

Run with:
    uvicorn app.main:app --reload

Then:
    curl -X POST http://localhost:8000/run \
        -H "Content-Type: application/json" \
        -d '{"message": "What is 42 * 17, and what is your refund policy?"}'
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .agent import Agent, AgentStep

app = FastAPI(
    title="Simple Agentic Workflow",
    description="A minimal FastAPI service that runs a tool-using Claude agent.",
    version="1.0.0",
)

# Instantiated once; anthropic.Anthropic() reads ANTHROPIC_API_KEY from the
# environment. Fails fast and clearly if it's missing.
try:
    agent = Agent()
except Exception:  # noqa: BLE001
    agent = None  # Created lazily / error surfaced per-request instead of at import time.


class RunRequest(BaseModel):
    message: str
    max_iterations: int | None = None


class StepOut(BaseModel):
    type: str
    tool_name: str | None = None
    content: object


class RunResponse(BaseModel):
    final_answer: str
    steps: list[StepOut]


def _serialize_steps(steps: list[AgentStep]) -> list[StepOut]:
    return [StepOut(type=s.type, tool_name=s.tool_name, content=s.content) for s in steps]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/run", response_model=RunResponse)
def run_agent(request: RunRequest) -> RunResponse:
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="`message` must not be empty.")

    try:
        agent_instance = Agent()  # cheap: just wraps the Anthropic client
        result = agent_instance.run(
            request.message,
            max_iterations=request.max_iterations or 6,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return RunResponse(
        final_answer=result.final_answer,
        steps=_serialize_steps(result.steps),
    )
