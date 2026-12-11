"""India indirect-tax helpers. These compute; they never file. Filing goes through a GST Suvidha Provider with
the taxpayer's OTP/DSC, which is why `tax.file_*` tools always require owner approval (see default policies)."""

from typing import Any

from ..tools import ToolContext, ToolSpec, register, schema

_ROW = {
    "type": "object",
    "properties": {
        "gstin": {"type": "string", "maxLength": 15},
        "invoice": {"type": "string", "maxLength": 40},
        "tax": {"type": "number"},
        "taxable_value": {"type": "number"},
    },
    "required": ["gstin", "invoice", "tax"],
    "additionalProperties": False,
}


async def _gst_reconcile(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    tol = float(args.get("tolerance", 1.0))
    portal = {(r["gstin"].upper(), r["invoice"].strip().upper()): r for r in args.get("portal", [])}
    by_gstin = {}
    for r in args.get("portal", []):
        by_gstin.setdefault(r["gstin"].upper(), []).append(r)
    rows, itc_at_risk = [], 0.0
    for b in args.get("books", []):
        key = (b["gstin"].upper(), b["invoice"].strip().upper())
        p = portal.pop(key, None)
        if p is None:
            status = "missing_in_2b" if b["gstin"].upper() not in by_gstin else "invoice_not_found"
            itc_at_risk += b["tax"]
        elif abs(p["tax"] - b["tax"]) > tol:
            status = "amount_mismatch"
            itc_at_risk += max(0.0, b["tax"] - p["tax"])
        else:
            status = "matched"
        rows.append({"gstin": b["gstin"], "invoice": b["invoice"], "tax_books": b["tax"], "tax_2b": p["tax"] if p else None, "status": status})
    for (gstin, inv), p in portal.items():
        rows.append({"gstin": gstin, "invoice": inv, "tax_books": None, "tax_2b": p["tax"], "status": "missing_in_books"})
    summary = {s: sum(1 for r in rows if r["status"] == s) for s in ("matched", "amount_mismatch", "missing_in_2b", "invoice_not_found", "missing_in_books")}
    return {"summary": summary, "itc_at_risk": round(itc_at_risk, 2), "rows": rows[:500]}


register(
    ToolSpec(
        "tax.gst_reconcile",
        "Reconcile a purchase register (books) against GSTR-2B (portal) by GSTIN + invoice number. Returns matched, mismatched and missing invoices and ITC at risk.",
        schema(
            {"books": {"type": "array", "items": _ROW, "maxItems": 20000}, "portal": {"type": "array", "items": _ROW, "maxItems": 20000}, "tolerance": {"type": "number", "minimum": 0}},
            ["books", "portal"],
        ),
        _gst_reconcile,
        app_id="tally",
    )
)


async def _gstin_validate(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    out = []
    for g in args["gstins"]:
        g = g.strip().upper()
        ok = len(g) == 15 and all(c in chars for c in g)
        if ok:
            total = 0
            for i, c in enumerate(g[:14]):
                v = chars.index(c) * (2 if i % 2 else 1)
                total += v // 36 + v % 36
            ok = chars[(36 - total % 36) % 36] == g[14]
        out.append({"gstin": g, "valid_checksum": ok, "state_code": g[:2] if ok else None})
    return {"results": out}


register(
    ToolSpec(
        "tax.gstin_validate",
        "Validate GSTIN format and checksum (offline). Use before reconciliation or vendor onboarding.",
        schema({"gstins": {"type": "array", "items": {"type": "string", "maxLength": 20}, "maxItems": 1000}}, ["gstins"]),
        _gstin_validate,
        app_id="tally",
    )
)


async def _prepare_filing(ctx: ToolContext, args: dict[str, Any]) -> str:
    return (
        f"Prepared {args['return_type']} for {args['period']}. Filing requires the taxpayer's OTP/DSC via the GST Suvidha "
        "Provider; an owner must approve and complete the final submission."
    )


register(
    ToolSpec(
        "tax.file_return",
        "Submit a prepared GST return through the connected GST Suvidha Provider. Always requires owner approval and the taxpayer's OTP/DSC.",
        schema(
            {"return_type": {"type": "string", "enum": ["GSTR-1", "GSTR-1A", "GSTR-3B", "GSTR-9"]}, "period": {"type": "string", "maxLength": 7}, "gstin": {"type": "string", "maxLength": 15}},
            ["return_type", "period", "gstin"],
        ),
        _prepare_filing,
        side_effect="external",
        app_id="tally",
        title=lambda a: f"File {a.get('return_type')} for {a.get('period')}",
        risk="high",
    )
)
