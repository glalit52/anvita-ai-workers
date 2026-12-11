"""Agent catalog registry. Vertical agents live in `catalog/agents/*.py` and register themselves on import."""

import importlib
import pkgutil

from .base import GENERALIST, AgentDef

CATALOG: dict[str, AgentDef] = {GENERALIST.id: GENERALIST}
_loaded = False


def register(agent: AgentDef) -> AgentDef:
    CATALOG[agent.id] = agent
    return agent


def load() -> dict[str, AgentDef]:
    global _loaded
    if not _loaded:
        try:
            from . import agents as pkg
        except ModuleNotFoundError:
            pkg = None
        if pkg is not None:
            for mod in pkgutil.iter_modules(pkg.__path__):
                importlib.import_module(f"{pkg.__name__}.{mod.name}")
        _loaded = True
    return CATALOG


def get_agent(agent_id: str | None) -> AgentDef:
    return load().get(agent_id or "anvita", GENERALIST)
