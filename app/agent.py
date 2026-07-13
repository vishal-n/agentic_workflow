"""
Core agentic loop.

The Agent sends the conversation to Claude along with tool definitions.
If Claude responds asking to use a tool, the agent executes that tool
locally and feeds the result back to Claude. This repeats until Claude
gives a final text answer (or a max number of iterations is reached).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import anthropic

from .tools import TOOL_FUNCTIONS, TOOL_SCHEMAS

MODEL_NAME = "claude-sonnet-5"
MAX_ITERATIONS = 6

SYSTEM_PROMPT = (
    "You are a helpful assistant with access to tools: a calculator, a clock, "
    "and a small internal knowledge base about company policies. "
    "Use tools whenever they would give you a more accurate answer than "
    "guessing. When you are done, give a clear, concise final answer."
)


@dataclass
class AgentStep:
    """A single step of the agent's reasoning, for transparency in the API response."""

    type: str  # "thought" | "tool_call" | "tool_result" | "final_answer"
    content: Any
    tool_name: str | None = None


@dataclass
class AgentResult:
    final_answer: str
    steps: list[AgentStep] = field(default_factory=list)


class Agent:
    def __init__(self, api_key: str | None = None, model: str = MODEL_NAME):
        self.client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
        self.model = model

    def run(self, user_message: str, max_iterations: int = MAX_ITERATIONS) -> AgentResult:
        messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]
        steps: list[AgentStep] = []

        for _ in range(max_iterations):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                tools=TOOL_SCHEMAS,
                messages=messages,
            )

            # Record any plain-text reasoning Claude produced this turn.
            text_parts = [block.text for block in response.content if block.type == "text"]
            if text_parts:
                steps.append(AgentStep(type="thought", content="\n".join(text_parts)))

            if response.stop_reason != "tool_use":
                final_answer = "\n".join(text_parts) if text_parts else ""
                steps.append(AgentStep(type="final_answer", content=final_answer))
                return AgentResult(final_answer=final_answer, steps=steps)

            # Claude wants to use one or more tools. Append its turn, then
            # execute each requested tool and send back the results.
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                steps.append(
                    AgentStep(type="tool_call", content=block.input, tool_name=block.name)
                )

                tool_fn = TOOL_FUNCTIONS.get(block.name)
                if tool_fn is None:
                    result_text = f"Unknown tool: {block.name}"
                else:
                    try:
                        result_text = tool_fn(**block.input)
                    except Exception as exc:  # noqa: BLE001
                        result_text = f"Tool error: {exc}"

                steps.append(
                    AgentStep(type="tool_result", content=result_text, tool_name=block.name)
                )

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result_text),
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        # Ran out of iterations without a final answer.
        fallback = "I wasn't able to reach a final answer within the allowed steps."
        steps.append(AgentStep(type="final_answer", content=fallback))
        return AgentResult(final_answer=fallback, steps=steps)
