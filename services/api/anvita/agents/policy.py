"""Policy engine: decides allow / approve / deny for every tool call, independent of what the model wants.

Rules are evaluated in priority order (lowest first); the first enabled rule whose tool pattern and condition
match wins. With no matching rule, the tool's declared side effect decides (see DEFAULT_BY_SIDE_EFFECT).
"""

import fnmatch
import re
from dataclasses import dataclass
from typing import Any

from ..models import Policy, Role

DEFAULT_BY_SIDE_EFFECT = {"none": "allow", "write": "allow", "external": "approve", "destructive": "deny"}


@dataclass(frozen=True)
class Decision:
    effect: str  # allow | approve | deny
    reason: str
    policy_id: Any = None
    approver_role: Role = Role.admin


def _get(data: Any, path: str) -> Any:
    cur = data
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur


def _num(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _domains(v: Any) -> list[str]:
    items = v if isinstance(v, list) else [v]
    return [str(x).rsplit("@", 1)[-1].lower() for x in items if x]


def matches(cond: dict[str, Any] | None, args: dict[str, Any]) -> bool:
    if not cond:
        return True
    if "all" in cond:
        return all(matches(c, args) for c in cond["all"])
    if "any" in cond:
        return any(matches(c, args) for c in cond["any"])
    if "not" in cond:
        return not matches(cond["not"], args)
    value, op, target = _get(args, cond.get("field", "")), cond.get("op", "eq"), cond.get("value")
    match op:
        case "exists":
            return value is not None
        case "eq":
            return value == target
        case "ne":
            return value != target
        case "gt" | "gte" | "lt" | "lte":
            a, b = _num(value), _num(target)
            if a is None or b is None:
                return False
            return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[op]
        case "in":
            return value in (target or [])
        case "not_in":
            return value not in (target or [])
        case "contains":
            return isinstance(value, (str, list)) and target in value
        case "matches":
            return isinstance(value, str) and re.search(str(target), value) is not None
        case "domain_not_in":
            allowed = {d.lower() for d in (target or [])}
            return any(d not in allowed for d in _domains(value))
        case "count_gt":
            return isinstance(value, list) and len(value) > (_num(target) or 0)
    return False


def evaluate(policies: list[Policy], tool_name: str, args: dict[str, Any], side_effect: str) -> Decision:
    for p in sorted(policies, key=lambda x: x.priority):
        if not p.enabled or not fnmatch.fnmatch(tool_name, p.tool_pattern):
            continue
        if matches(p.condition, args):
            return Decision(p.effect, f"Policy “{p.name}”", p.id, p.approver_role)
    effect = DEFAULT_BY_SIDE_EFFECT.get(side_effect, "approve")
    return Decision(effect, f"Default rule for {side_effect} actions")


def default_policies(company_domain: str | None) -> list[dict[str, Any]]:
    """Safe defaults seeded into every new workspace. Admins can edit or disable all but the delete guard."""
    internal = [company_domain] if company_domain else []
    return [
        {"name": "Never delete records", "priority": 1, "tool_pattern": "*.delete*", "condition": {}, "effect": "deny", "builtin": True},
        {
            "name": "External email needs approval",
            "priority": 10,
            "tool_pattern": "email.send",
            "condition": {"field": "to", "op": "domain_not_in", "value": internal},
            "effect": "approve",
            "approver_role": Role.admin,
        },
        {
            "name": "Payments and refunds need approval",
            "priority": 10,
            "tool_pattern": "payments.*",
            "condition": {},
            "effect": "approve",
            "approver_role": Role.admin,
        },
        {
            "name": "Tax and statutory filings need approval",
            "priority": 10,
            "tool_pattern": "tax.file*",
            "condition": {},
            "effect": "approve",
            "approver_role": Role.owner,
        },
        {
            "name": "Bulk messages need approval",
            "priority": 20,
            "tool_pattern": "messaging.*",
            "condition": {"field": "recipients", "op": "count_gt", "value": 25},
            "effect": "approve",
            "approver_role": Role.admin,
        },
        {
            "name": "Security containment actions need approval",
            "priority": 20,
            "tool_pattern": "security.contain*",
            "condition": {},
            "effect": "approve",
            "approver_role": Role.admin,
        },
        {
            "name": "Patient communications need clinician approval",
            "priority": 20,
            "tool_pattern": "health.notify*",
            "condition": {},
            "effect": "approve",
            "approver_role": Role.builder,
        },
    ]
