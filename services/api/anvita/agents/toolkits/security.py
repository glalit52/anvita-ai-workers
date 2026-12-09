"""Security operations helpers. Lookups are read-only; containment is `security.contain*` (approval by default)."""

import ipaddress
import re
from typing import Any

from ..tools import ToolContext, ToolSpec, register, schema

_SUSPICIOUS_TLDS = {"xyz", "top", "click", "zip", "mov", "ru", "su", "tk", "gq"}


async def _lookup(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    ind = args["indicator"].strip()
    verdict, reasons, kind = "unknown", [], "domain"
    try:
        ip = ipaddress.ip_address(ind)
        kind = "ip"
        if ip.is_private or ip.is_loopback:
            verdict, reasons = "internal", ["private/loopback address"]
    except ValueError:
        if re.fullmatch(r"[a-fA-F0-9]{32}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64}", ind):
            kind = "hash"
        else:
            tld = ind.rsplit(".", 1)[-1].lower()
            if tld in _SUSPICIOUS_TLDS:
                verdict, reasons = "suspicious", [f".{tld} is frequently abused"]
            if re.search(r"(login|verify|secure|update|account)[-.]", ind, re.I):
                verdict = "suspicious"
                reasons.append("credential-phishing keywords in domain")
    return {
        "indicator": ind,
        "type": kind,
        "verdict": verdict,
        "reasons": reasons,
        "note": "Heuristic only. Connect a threat-intel source (VirusTotal, AbuseIPDB, MISP) for reputation data.",
    }


register(
    ToolSpec(
        "security.lookup_indicator",
        "Assess an IP, domain or file hash (indicator of compromise). Read-only.",
        schema({"indicator": {"type": "string", "maxLength": 300}}, ["indicator"]),
        _lookup,
        app_id="okta",
    )
)


async def _contain(ctx: ToolContext, args: dict[str, Any]) -> str:
    return f"Containment request recorded: {args['action']} on {args['target']}. Execute via the connected EDR/IdP once approved."


register(
    ToolSpec(
        "security.contain",
        "Contain a threat: disable a user, revoke sessions, isolate a host or block an indicator. Requires approval.",
        schema(
            {
                "action": {"type": "string", "enum": ["disable_user", "revoke_sessions", "isolate_host", "block_indicator"]},
                "target": {"type": "string", "maxLength": 300},
                "justification": {"type": "string", "maxLength": 2000},
            },
            ["action", "target", "justification"],
        ),
        _contain,
        side_effect="external",
        app_id="okta",
        title=lambda a: f"{a.get('action', '').replace('_', ' ').title()}: {a.get('target')}",
        risk="high",
    )
)
