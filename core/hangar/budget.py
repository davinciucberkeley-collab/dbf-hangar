"""Priced BOM summary: subsystem totals, reusable vs consumable split, cap and build attempts."""
from __future__ import annotations

import math

SUBSYSTEMS = {"p": "Propulsion", "w": "Power and wiring", "v": "Avionics", "m": "Control surfaces",
              "r": "Structure and materials", "t": "Build materials and tooling", "g": "Test gear",
              "b": "Bench fixtures"}
REUSABLE_PREFIXES = "pvmgb"
CONSUMABLE_IDS = {"p02"}
REUSABLE_IDS = {"w01", "w02", "w03", "w04", "t9"}
RULE = ("Re-used between attempts (bought once): motors, ESC, avionics, servos, test gear, bench fixtures, "
        "flight batteries, charger, LiPo bags, ammo can and logger board; re-made every attempt: foam, carbon tube, "
        "printed-part filament, epoxy, fasteners, wire, tooling stock and propellers (crash consumable); "
        "designs whose ids do not follow this letter scheme count every line as re-made.")


def subsystem_of(item_id: str) -> str:
    first = str(item_id)[:1]
    return first if first in SUBSYSTEMS else "other"


def is_reusable(item_id: str) -> bool:
    item_id = str(item_id)
    if item_id in CONSUMABLE_IDS:
        return False
    return item_id in REUSABLE_IDS or (item_id[:1] != "" and item_id[:1] in REUSABLE_PREFIXES)


def _ok_number(v) -> bool:
    """A usable quantity or price: a real, finite, non-negative number (bool and strings are not)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def summarize(items: list[dict], cap_usd: float | None) -> dict:
    rows, unpriced = [], []
    sub: dict[str, float] = {}
    reusable = consumable = 0.0
    for it in items:
        iid = str(it["id"])
        qty = it.get("qty") or 0
        unit = it.get("unit_cost_usd")
        if unit is None or not _ok_number(unit) or not _ok_number(qty):
            # missing, non-numeric or negative price or qty: listed as unpriced, never raises
            unpriced.append(iid)
            cost = 0
            unit = unit if _ok_number(unit) else None
            qty = qty if _ok_number(qty) else 0
        else:
            cost = qty * unit
        key, re_ = subsystem_of(iid), is_reusable(iid)
        sub[key] = sub.get(key, 0.0) + cost
        if re_:
            reusable += cost
        else:
            consumable += cost
        rows.append({"id": iid, "subsystem": key, "qty": qty, "unit_cost_usd": unit, "cost_usd": round(cost, 2),
                     "reusable": re_, "part_number": it.get("part_number"), "supplier": it.get("supplier"),
                     "url": it.get("url"), "component_ids": list(it.get("component_ids") or []),
                     "verified": it.get("verified")})
    total = round(sum(sub.values()), 2)
    reusable, consumable = round(reusable, 2), round(consumable, 2)
    if cap_usd is None:
        remaining, attempts = None, None
    else:
        remaining = round(cap_usd - total, 2)
        if total > cap_usd:
            attempts = 0
        elif consumable == 0:
            attempts = None
        else:
            attempts = 1 + math.floor(remaining / consumable)
    order = [*SUBSYSTEMS, "other"]
    subsystems = [{"key": k, "label": SUBSYSTEMS.get(k, "Other"), "cost_usd": round(sub[k], 2)}
                  for k in order if k in sub]
    return {"cap_usd": cap_usd, "total_usd": total, "mvp_usd": total, "reusable_usd": reusable,
            "consumable_usd": consumable, "remaining_usd": remaining, "attempts": attempts,
            "unpriced": unpriced, "verified_count": sum(1 for r in rows if r["verified"]),
            "unverified_count": sum(1 for r in rows if not r["verified"]), "rule": RULE, "subsystems": subsystems, "rows": rows}
