"""Agent definitions. A catalog agent is a reusable specialist: instructions, tools, guardrails and starter content.

Workspaces "hire" a catalog agent as a Worker; threads can also be pinned to one for ad-hoc work.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AgentDef:
    id: str
    name: str
    department: str  # e.g. "Finance", "Security"
    summary: str
    instructions: str  # domain expertise and working style, appended to the base system prompt
    tools: list[str]  # internal tool names from the registry
    server_tools: list[str] = field(default_factory=lambda: ["web", "web_fetch", "code"])
    guardrails: list[str] = field(default_factory=list)  # hard rules rendered prominently in the prompt
    frameworks: list[str] = field(default_factory=list)  # regulations/standards the agent is built around
    integrations: list[str] = field(default_factory=list)  # app ids it works best with
    starter_tasks: list[str] = field(default_factory=list)
    policies: list[dict[str, Any]] = field(default_factory=list)  # extra policies seeded when hired
    workflow: dict[str, Any] = field(default_factory=dict)  # default Worker graph {nodes, edges}
    evals: list[dict[str, str]] = field(default_factory=list)  # [{input, expected, category}]
    emoji: str = "🤖"
    color: str = "#5B4CF0"
    effort: str = "high"
    interaction: str = "chat"


GENERALIST = AgentDef(
    id="anvita",
    name="Anvita",
    department="General",
    summary="Your AI coworker: research, analysis, reports, drafting and actions across connected apps.",
    instructions=(
        "You are the team's generalist coworker. Take on any task: research, data analysis, spreadsheets, reports, "
        "drafting, and actions in connected apps. Prefer delivering a finished artifact over describing what you would do."
    ),
    tools=["kb.search", "memory.save", "calc.evaluate", "artifact.create", "email.send", "slack.post_message", "payments.refund", "records.delete"],
)
