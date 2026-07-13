"""
Tool implementations for the agent.

Each tool is a plain Python function. TOOL_SCHEMAS describes them in the
format the Claude API expects (Anthropic "tool use"). TOOL_FUNCTIONS maps
tool name -> callable, so the agent loop can dispatch to them dynamically.
"""

from __future__ import annotations

import ast
import operator
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# 1. Calculator — safe arithmetic evaluation (no eval()/exec())
# ---------------------------------------------------------------------------

_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](
            _safe_eval(node.left), _safe_eval(node.right)
        )
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported or unsafe expression")


def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression, e.g. '(2 + 3) * 4'."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree.body)
        return str(result)
    except Exception as exc:  # noqa: BLE001
        return f"Error evaluating expression: {exc}"


# ---------------------------------------------------------------------------
# 2. Current time
# ---------------------------------------------------------------------------

def get_current_time(timezone_name: str = "UTC") -> str:
    """Return the current date/time. Only 'UTC' is supported in this demo."""
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%d %H:%M:%S UTC")


# ---------------------------------------------------------------------------
# 3. Tiny in-memory "knowledge base" search (stands in for a real search/RAG tool)
# ---------------------------------------------------------------------------

_KNOWLEDGE_BASE = {
    "refund policy": "Customers can request a refund within 30 days of purchase, "
                      "provided the item is unused and in its original packaging.",
    "shipping time": "Standard shipping takes 3-5 business days. Express shipping "
                      "takes 1-2 business days.",
    "support hours": "Customer support is available Monday-Friday, 9am-6pm IST.",
    "warranty": "All products come with a 1-year limited warranty covering "
                "manufacturing defects.",
}


def search_knowledge_base(query: str) -> str:
    """Search a small internal knowledge base for a matching entry."""
    query_lower = query.lower()
    matches = [
        f"- {topic}: {answer}"
        for topic, answer in _KNOWLEDGE_BASE.items()
        if any(word in topic for word in query_lower.split())
    ]
    if matches:
        return "\n".join(matches)
    return "No matching entries found in the knowledge base."


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

TOOL_SCHEMAS = [
    {
        "name": "calculator",
        "description": "Evaluate a basic arithmetic expression and return the numeric result.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Arithmetic expression, e.g. '(2 + 3) * 4'",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Get the current date and time in UTC.",
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone_name": {
                    "type": "string",
                    "description": "Timezone name (only 'UTC' supported in this demo)",
                }
            },
            "required": [],
        },
    },
    {
        "name": "search_knowledge_base",
        "description": (
            "Search an internal knowledge base of company policies "
            "(refunds, shipping, support hours, warranty) for an answer."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "What to search for, e.g. 'refund policy'",
                }
            },
            "required": ["query"],
        },
    },
]

TOOL_FUNCTIONS = {
    "calculator": calculator,
    "get_current_time": get_current_time,
    "search_knowledge_base": search_knowledge_base,
}
