"""Evaluate any user-given route with the paper's objective (Roca-Riu et al., 2012, Eqs. 1-7).

A route is the ordered list of stops after the city gate (Glories), using stop ids or names
from Nodes/N-All-Sol.csv, e.g.  "City gate -> SM-214 -> SM-328 -> SF-BN"  (the gate is optional).
The cost is computed with `evaluate_route`, exactly as for the optimised routes, so results are
directly comparable with HiGHS / CP-SAT / Timefold / pymoo / Hexaly.

Legs not in Cost_matrix.csv
---------------------------
The stop-to-stop arcs in the cost matrix were filtered to 5-15 min, so short legs between
consecutive stops of a real line are usually missing. For those legs the time and distance are
estimated as
    distance = straight-line (haversine) distance * circuity,  time = distance / bus speed
with circuity = median(network / straight-line distance) over the existing arcs (~1.46) and the
same 18 km/h in-city bus speed. Every leg is reported with its source ("data" or "estimated");
use --strict to refuse estimated legs.

Usage
-----
python b6_evaluate_route.py --route "City gate -> SM-214 -> SM-328 -> SB-483 -> SF-BN"
python b6_evaluate_route.py --route "Tetuan, Diagonal, La Bonanova" --label "my route"
python b6_evaluate_route.py --routes-file my_routes.txt        # one route per line, optional "label: route"
python b6_evaluate_route.py --line E11 --route "..."            # line: demand, parameters and city gate

From Python:
    from b6_evaluate_route import evaluate_custom_route
    res = evaluate_custom_route("SM-214 -> SM-328 -> SF-BN", line="E11")
    res["objective"], res["operator_cost"], res["user_cost"], res["legs"]
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import replace
from pathlib import Path

import pandas as pd

from bndp_common import (DEFAULT_LINE, append_summary, GATE_ID, ROOT, Instance, Params, add_line_args, evaluate_route, line_params,
                         load_instance, params_from_args)

STOPS_FILE = ROOT / "Nodes/N-All-Sol.csv"
GATE_LONLAT = {GATE_ID: (2.184459824628127, 41.401546206394364)}  # Glories, as in 15-Edges-IU-Bus.ipynb
BUS_SPEED_KMH = 18.0
GATE_TOKENS = {"gate", "city gate", "citygate"}

_cache: dict = {}


def _coords() -> dict[str, tuple[float, float]]:
    if "xy" not in _cache:
        df = pd.read_csv(STOPS_FILE, dtype={"id": str})
        xy = {}
        for sid, geom in zip(df["id"], df["geometry"]):
            lon, lat = map(float, re.findall(r"-?\d+\.?\d*", geom)[:2])
            xy[sid] = (lon, lat)
        xy.update(GATE_LONLAT)  # a gate that is also a stop of N-All-Sol.csv already has coordinates
        _cache["xy"] = xy
        _cache["names"] = df[["id", "name"]]
    return _cache["xy"]


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def calibrated_circuity(inst: Instance) -> float:
    """Median ratio network distance / straight-line distance over the existing arcs."""
    xy = _coords()
    ratios = sorted(d / haversine_km(xy[k], xy[l]) for (k, l), (_, d) in inst.arcs.items()
                    if k in xy and l in xy and haversine_km(xy[k], xy[l]) > 0)
    return ratios[len(ratios) // 2]


def parse_route(route: str | list[str], inst: Instance) -> list[str]:
    """Stop ids from a route given as a list or as a string separated by '->' or ','."""
    tokens = route if isinstance(route, list) else re.split(r"->|,|;", route)
    tokens = [t.strip() for t in tokens if t.strip()]
    _coords()
    names = _cache["names"]
    ids = []
    for t in tokens:
        if t.lower() in GATE_TOKENS | {inst.gate.lower(), inst.names.get(inst.gate, inst.gate).lower()} or (
                inst.gate == GATE_ID and t.lower() in {"glories", "glòries"}):
            if ids:
                raise ValueError("the city gate can only be at the start of the route")
            continue
        if t in inst.poi_cost:
            ids.append(t)
            continue
        match = names[names["name"].str.lower() == t.lower()]["id"].tolist()
        if len(match) == 1:
            ids.append(match[0])
        elif len(match) > 1:
            raise ValueError(f"stop name '{t}' is ambiguous, use one of the ids: {match}")
        else:
            raise ValueError(f"unknown stop '{t}' (not an id or name in {STOPS_FILE.name})")
    if not ids:
        raise ValueError("the route has no stops")
    return ids


def evaluate_custom_route(
    route: str | list[str],
    inst: Instance | None = None,
    prm: Params | None = None,
    circuity: float | None = None,
    speed_kmh: float = BUS_SPEED_KMH,
    strict: bool = False,
    line: str = DEFAULT_LINE,
) -> dict:
    """Objective, costs and per-leg details of a user-given route of `line` (ignored if `inst` is given)."""
    if inst is None:
        if ("inst", line) not in _cache:
            _cache[("inst", line)] = load_instance(line)
        inst = _cache[("inst", line)]
    prm = prm or line_params(inst.line)
    ids = parse_route(route, inst)
    if len(set(ids)) != len(ids):
        raise ValueError("the route visits a stop twice")
    if circuity is None:
        if ("circuity", inst.line) not in _cache:
            _cache[("circuity", inst.line)] = calibrated_circuity(inst)
        circuity = _cache[("circuity", inst.line)]
    xy = _coords()

    arcs = dict(inst.arcs)
    legs = []
    for a, b in zip([inst.gate] + ids[:-1], ids):
        if (a, b) in inst.arcs:
            t, d = inst.arcs[(a, b)]
            src = "data"
        else:
            if strict:
                raise ValueError(f"leg {a} -> {b} is not in Cost_matrix.csv (remove --strict to estimate it)")
            if a not in xy:
                raise ValueError(f"no coordinates for city gate '{a}' to estimate the leg {a} -> {b}; "
                                 f"add them to GATE_LONLAT in {Path(__file__).name} or use a leg in Cost_matrix.csv")
            d = haversine_km(xy[a], xy[b]) * circuity
            t = d / speed_kmh * 60
            arcs[(a, b)] = (t, d)
            src = "estimated"
        legs.append({"from": a, "from_name": inst.names.get(a, a), "to": b, "to_name": inst.names.get(b, b),
                     "time_min": t, "length_km": d, "source": src})

    res = evaluate_route(replace(inst, arcs=arcs), prm, ids)
    res.update({
        "route_names": [inst.names.get(k, k) for k in ids],
        "legs": legs,
        "n_estimated_legs": sum(leg["source"] == "estimated" for leg in legs),
        "circuity": circuity,
        "speed_kmh": speed_kmh,
    })
    return res


def _read_routes(args) -> list[tuple[str, str]]:
    routes = []
    if args.route:
        routes += [(args.label or f"route{i + 1}", r) for i, r in enumerate(args.route)]
    if args.routes_file:
        for line in Path(args.routes_file).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            label, sep, r = line.partition(":")
            if sep and "->" not in label:
                routes.append((label.strip(), r))
            else:
                routes.append((f"route{len(routes) + 1}", line))
    if not routes:
        raise SystemExit("give --route or --routes-file")
    return routes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--route", nargs="+", default=None, help='route(s), e.g. "City gate -> SM-214 -> SF-BN"')
    ap.add_argument("--label", default=None, help="label of the route (single --route)")
    ap.add_argument("--routes-file", default=None, help='text file, one route per line, optional "label: route"')
    ap.add_argument("--circuity", type=float, default=None, help="detour factor for estimated legs (default: calibrated)")
    ap.add_argument("--speed", type=float, default=BUS_SPEED_KMH, help="bus speed for estimated legs (km/h)")
    ap.add_argument("--strict", action="store_true", help="fail if a leg is not in Cost_matrix.csv")
    ap.add_argument("--out-dir", default=str(ROOT / "results/routes"))
    add_line_args(ap)
    args = ap.parse_args()
    prm = params_from_args(args)

    print(f"Loading data for line {args.line}...", flush=True)
    inst = load_instance(args.line)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for label, r in _read_routes(args):
        res = evaluate_custom_route(r, inst, prm, args.circuity, args.speed, args.strict)
        print(f"\n[{label}] Gate -> " + " -> ".join(res["route_names"]))
        for leg in res["legs"]:
            print(f"    {leg['from_name'][:32]:32} -> {leg['to_name'][:32]:32} {leg['time_min']:6.2f} min "
                  f"{leg['length_km']:5.2f} km  {leg['source']}")
        print(f"  obj={res['objective']:.2f} C_O={res['operator_cost']:.2f} C_U={res['user_cost']:.2f} "
              f"buses={res['buses']} T_C={res['city_time_min']:.1f}min L={res['length_km']:.2f}km "
              f"avg user time={res['avg_user_time_min']:.1f}min estimated legs={res['n_estimated_legs']}")
        safe = re.sub(r"[^\w-]+", "_", label)
        (out_dir / f"{inst.line}_{safe}.json").write_text(json.dumps({"label": label, "params": vars(prm), **res},
                                                        indent=2, ensure_ascii=False))
        rows.append({"line": inst.line, "label": label, "n_stops": res["n_stops"], "objective": res["objective"],
                     "operator_cost": res["operator_cost"], "user_cost": res["user_cost"], "buses": res["buses"],
                     "city_time_min": res["city_time_min"], "length_km": res["length_km"],
                     "avg_user_time_min": res["avg_user_time_min"], "n_estimated_legs": res["n_estimated_legs"],
                     "route": " -> ".join(res["route"])})
    df = pd.DataFrame(rows)
    append_summary(df, out_dir / "summary.csv")
    print("\n" + df.drop(columns="route").to_string(index=False))


if __name__ == "__main__":
    main()
