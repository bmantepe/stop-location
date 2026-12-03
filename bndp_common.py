"""Shared data loading, parameters and route evaluation for the interurban BNDP.

Implements the cost functions of Roca-Riu, Estrada & Trapote (2012),
"The design of interurban bus networks in city centers", for a single
interurban route entering Barcelona through a city gate.

Lines: the line to optimise (--line, default E11) selects
  - its demand: the row of Demand_matrix.csv whose index is the line,
  - its operation: frequency (buses/h), travel_time (origin -> gate, min) and
    rest_driver (min) from parameters.csv,
  - its city gate: the optional `city_gate` column of parameters.csv (an `origen` id of
    Cost_matrix.csv); Glories is used while that column is missing or empty.
Line names are matched case-insensitively, also ignoring a variant suffix: "E11" matches
"e11.1" in parameters.csv.

Units: times in minutes in the data, converted to hours for costs; distances in km.
"""

from __future__ import annotations

import argparse
import geopandas as gpd
from shapely import wkt
import heapq
import math
import random
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
COST_MATRIX = ROOT / "Data/Feed_optimization/Cost_matrix.csv"
DEMAND_MATRIX = ROOT / "Data/Feed_optimization/Demand_matrix.csv"
LINE_PARAMETERS = ROOT / "Data/Feed_optimization/parameters.csv"
STOPS_FILE = ROOT / "Nodes/N-All-Sol.csv"
POI_FILE = ROOT / "Nodes/N-POIs.csv"
GATE_ID = "Glories - City Gate"   # default city gate (lines without `city_gate` in parameters.csv)
DEFAULT_LINE = "E11"
LINE_PARAMS = ("frequency", "t_outside_h", "t_rest_h")  # taken from parameters.csv


@dataclass
class Params:
    rho_operator: float = 0.5
    rho_user: float = 0.5
    vot: float = 12.0                # €/h
    p_terminals: int = 1             # max number of terminals |P| <= p
    frequency: float = 4.4           # buses/h
    t_outside_h: float = 45 / 60     # T_A, origin -> gate (h)
    t_rest_h: float = 5.8333 / 60    # T_rest (h)
    cd: float = 0.55                 # €/km
    ct: float = 55.81                # €/(bus·h)
    t0: float = 5.0                  # hours of service
    w_iu: float = 1.0                # perception weight of in-city interurban in-vehicle time


@dataclass
class Instance:
    stops: list[str]                                   # candidate stops (excluding gate)
    pois: list[str]
    demand: dict[str, float]                           # poi -> trips
    arcs: dict[tuple[str, str], tuple[float, float]]   # (from, to) -> (minutes, km); from may be the gate
    poi_cost: dict[str, dict[str, float]]              # stop -> {poi: perceived minutes stop -> poi}
    names: dict[str, str] = field(default_factory=dict)
    poi_names: dict[str, str] = field(default_factory=dict)
    line: str = DEFAULT_LINE
    gate: str = GATE_ID

    def out_arcs(self) -> dict[str, list[tuple[str, float, float]]]:
        out: dict[str, list[tuple[str, float, float]]] = {}
        for (k, l), (t, d) in self.arcs.items():
            out.setdefault(k, []).append((l, t, d))
        return out


def _match_line(line: str, options, what: str) -> str:
    """Exact (case-insensitive) match, else match ignoring a ".N" variant suffix."""
    opts = [str(o) for o in options]
    exact = [o for o in opts if o.lower() == str(line).strip().lower()]
    if exact:
        return exact[0]
    key = str(line).strip().lower().split(".")[0]
    loose = [o for o in opts if o.lower().split(".")[0] == key]
    if len(loose) == 1:
        return loose[0]
    if not loose:
        raise ValueError(f"line '{line}' not found in {what}; available: {opts}")
    raise ValueError(f"line '{line}' is ambiguous in {what}: {loose}; give the exact name")


def line_parameters(line: str = DEFAULT_LINE) -> dict:
    """Row of parameters.csv for the line (keys: line, frequency, travel_time, rest_driver[, city_gate])."""
    df = pd.read_csv(LINE_PARAMETERS, dtype={"line": str})
    name = _match_line(line, df["line"], LINE_PARAMETERS.name)
    return df[df["line"] == name].iloc[0].to_dict()


def line_params(line: str = DEFAULT_LINE, **overrides) -> Params:
    """Params of a line: frequency, T_A and T_rest from parameters.csv, the rest from Params
    defaults; any non-None override (e.g. from the command line) wins."""
    row = line_parameters(line)
    prm = Params(frequency=float(row["frequency"]), t_outside_h=float(row["travel_time"]) / 60,
                 t_rest_h=float(row["rest_driver"]) / 60)
    for k, v in overrides.items():
        if v is not None:
            setattr(prm, k, v)
    return prm


def add_line_args(ap: argparse.ArgumentParser) -> None:
    """--line plus one flag per model parameter (default: parameters.csv / Params defaults)."""
    ap.add_argument("--line", default=DEFAULT_LINE,
                    help=f"line to optimise (Demand_matrix.csv index / parameters.csv line), default {DEFAULT_LINE}")
    for name, val in vars(Params()).items():
        src = "parameters.csv of the line" if name in LINE_PARAMS else str(val)
        ap.add_argument(f"--{name.replace('_', '-')}", type=type(val), default=None, help=f"default: {src}")


def params_from_args(args: argparse.Namespace) -> Params:
    return line_params(args.line, **{k: getattr(args, k) for k in vars(Params())})


def append_summary(df: pd.DataFrame, path: Path) -> None:
    """Append rows to a summary CSV; if the existing columns differ (e.g. an older file without
    `line`), the file is rewritten with the union of columns so values stay aligned."""
    path = Path(path)
    if path.exists():
        old = pd.read_csv(path)
        if list(old.columns) != list(df.columns):
            if "line" not in old.columns and "line" in df.columns:
                old.insert(0, "line", DEFAULT_LINE)  # rows written before lines existed were all E11
            pd.concat([old, df], ignore_index=True).to_csv(path, index=False)
            return
    df.to_csv(path, index=False, mode="a", header=not path.exists())

BUS_CANDIDATES = ROOT / "Nodes/N-Bus-Sol.csv"
OTHER_CANDIDATES = [ROOT / "Nodes/N-FGC-Sol.csv", ROOT / "Nodes/N-Metro-Sol.csv", ROOT / "Nodes/N-Tram-Sol.csv"]
EXCHANGES = ROOT / "Edges/Exchanges.csv"   # full file: one row per walking transfer from every bus candidate
METRIC_CRS = "EPSG:25831"
RAIL_MODES = {"IU + Bus - Metro": "Metro", "IU + Bus - Tram": "Tram", "IU + Bus - FGC": "FGC"}


def filter_stops(radius: float | None = 400, min_bus_lines: int = 4, hub_spacing_factor: float = 1,
                 verbose: bool = True) -> list[str]:
    """Reduce the interurban bus candidates (SB-*) as in 12-1-Stop-Reduction-Claude.ipynb.

    Score of a stop = number of distinct lines (bus, metro, tram, FGC) reachable at the stop or by
    a walking transfer. Stops are considered from highest to lowest score (ties: most isolated first).
      1. Hubs (rail transfer, or >= min_bus_lines lines at the stop or at one neighbouring stop) are
         kept unless a kept stop lies within hub_spacing_factor * radius.
      2. Any other stop is kept if no kept stop lies within radius, so isolated stops are kept and
         every removed stop has a kept stop within `radius` metres.
    Metro / FGC / Tram candidates are not filtered. radius None or <= 0 keeps every bus candidate.
    Returns the kept bus candidate ids.
    """
    bus = pd.read_csv(BUS_CANDIDATES, usecols=["id", "geometry"]).dropna().drop_duplicates("id")
    ids = bus["id"].astype(str).tolist()
    if radius is None or radius <= 0:
        return ids

    pts = gpd.GeoSeries(bus["geometry"].map(wkt.loads).values, crs="EPSG:4326").to_crs(METRIC_CRS)
    xy = np.c_[pts.x.to_numpy(), pts.y.to_numpy()]
    dist = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))  # metres, n x n
    np.fill_diagonal(dist, np.inf)

    ex = pd.read_csv(EXCHANGES, usecols=["origen", "dest", "mode", "lines", "type"])
    ex = ex[ex["origen"].isin(set(ids)) & ex["dest"].notna()].copy()
    ex["line"] = ex["lines"].str.rsplit(" - ", n=1).str[-1]
    at_stop = ex[ex["type"].eq("Exchange - Self")]
    walk = ex[ex["type"].eq("Exchange")]
    bus_walk = walk[walk["mode"].eq("IU + Bus - Bus")]
    rail_walk = walk[walk["mode"].isin(RAIL_MODES)]

    reach = pd.concat([
        at_stop[["origen", "line"]],
        bus_walk[["origen", "line"]],
        rail_walk.assign(line=rail_walk["mode"].map(RAIL_MODES) + ":" + rail_walk["line"])[["origen", "line"]],
    ])
    score = reach.groupby("origen")["line"].nunique().reindex(ids, fill_value=0)
    lines_at_stop = at_stop.groupby("origen")["line"].nunique().reindex(ids, fill_value=0)
    lines_neighbour = (  # most lines at one neighbouring stop (stop id = last part of B-<line>-<stop_id>)
        bus_walk.assign(dest_stop=bus_walk["dest"].str.rsplit("-", n=1).str[-1])
        .groupby(["origen", "dest_stop"])["line"].nunique().groupby(level=0).max()
        .reindex(ids, fill_value=0)
    )
    is_hub = (
        pd.Series(ids, index=ids).isin(set(rail_walk["origen"]))
        | (lines_at_stop >= min_bus_lines) | (lines_neighbour >= min_bus_lines)
    ).to_numpy()

    nn = dist.min(axis=1)
    order = sorted(range(len(ids)), key=lambda i: (-score.iloc[i], -nn[i], i))  # ties: file order, as in the notebook
    kept = np.zeros(len(ids), dtype=bool)

    def free(i: int, r: float) -> bool:  # no kept stop within r metres
        return r <= 0 or not (kept & (dist[i] <= r)).any()

    for i in order:                                   # 1. hubs
        if is_hub[i] and free(i, hub_spacing_factor * radius):
            kept[i] = True
    for i in order:                                   # 2. geographic coverage
        if not kept[i] and free(i, radius):
            kept[i] = True

    keep = sorted(i for i, k in zip(ids, kept) if k)
    if verbose:
        print(f"filter_stops(radius={radius}, min_bus_lines={min_bus_lines}, hub_spacing_factor={hub_spacing_factor}):"
              f" kept {len(keep)} of {len(ids)} bus candidates")
    return keep


def load_instance(
    line: str = DEFAULT_LINE, sample_stops: int | None = None, seed: int = 0, radius: float | None = 400,
    min_bus_lines: int = 4, hub_spacing_factor: float = 1,
) -> Instance:
    """Load the instance of a line, or a random subset of `sample_stops` candidate stops (for testing).

    Bus candidates are reduced with filter_stops(radius, min_bus_lines, hub_spacing_factor);
    Metro / FGC / Tram candidates, the city gate and the POIs are never filtered out.
    """
    bus_all = pd.read_csv(BUS_CANDIDATES, dtype={"id": str})
    removed = set(bus_all["id"]) - set(filter_stops(radius, min_bus_lines, hub_spacing_factor))

    cm = pd.read_csv(COST_MATRIX, dtype={"origen": str, "dest": str}).drop_duplicates()
    cm = cm[~cm["origen"].isin(removed) & ~cm["dest"].isin(removed)]

    dups = cm.duplicated(["origen", "dest"]).sum()
    if dups:
        raise ValueError(f"{dups} (origen, dest) pairs with conflicting values in the cost matrix")

    poi_rows = cm[cm["distance"].isna()]
    arc_rows = cm[cm["distance"].notna()]

    dm = pd.read_csv(DEMAND_MATRIX, index_col=0)
    dm.index = dm.index.astype(str)
    line_name = _match_line(line, dm.index, DEMAND_MATRIX.name)
    row = dm.loc[line_name]
    if isinstance(row, pd.DataFrame):
        raise ValueError(f"line '{line_name}' has {len(row)} rows in {DEMAND_MATRIX.name}")
    demand = {str(c): float(v) for c, v in row.items() if v > 0}

    gate = line_parameters(line).get("city_gate")
    gate = str(gate).strip() if isinstance(gate, str) and gate.strip() else GATE_ID
    if gate not in set(arc_rows["origen"]):
        raise ValueError(f"city gate '{gate}' of line {line_name} has no arcs in {COST_MATRIX.name}")

    cand = pd.concat([bus_all] + [pd.read_csv(f, dtype={"id": str}) for f in OTHER_CANDIDATES], ignore_index=True)
    cand = cand[~cand["id"].isin(removed)]
    names = dict(zip(cand["id"], cand["name"]))
    names[gate] = gate
    poi_df = pd.read_csv(POI_FILE, dtype={"id": str})
    poi_names = dict(zip(poi_df["id"], poi_df["id"]))

    # A stop is usable only if it is a candidate, has POI costs and can be reached by the bus.
    stops_with_poi = set(poi_rows["origen"])
    arc_nodes = set(arc_rows["dest"])
    stops = sorted(set(cand["id"]) & stops_with_poi & arc_nodes)
    stop_set = set(stops)

    arcs = {}
    for k, l, t, d in arc_rows[["origen", "dest", "cost", "distance"]].itertuples(index=False):
        if (k == gate or k in stop_set) and l in stop_set and k != l:
            arcs[(k, l)] = (float(t), float(d))

    poi_cost: dict[str, dict[str, float]] = {k: {} for k in stops}
    for k, j, c in poi_rows[["origen", "dest", "cost"]].itertuples(index=False):
        if k in stop_set and j in demand:
            poi_cost[k][j] = float(c)

    pois = sorted(demand, key=str)
    missing = [j for j in pois if not any(j in poi_cost[k] for k in stops)]
    if missing:
        raise ValueError(f"POIs without any stop -> POI path: {missing}")

    inst = Instance(stops=stops, pois=pois, demand=demand, arcs=arcs, poi_cost=poi_cost, names=names,
                    poi_names=poi_names, line=line_name, gate=gate)
    return subset_instance(inst, sample_stops, seed) if sample_stops else inst


def subset_instance(inst: Instance, n_stops: int, seed: int = 0) -> Instance:
    """Random subset of `n_stops` candidate stops (arcs and POI costs restricted accordingly)."""
    if n_stops >= len(inst.stops):
        return inst
    stops = sorted(random.Random(seed).sample(inst.stops, n_stops))
    s = set(stops)
    arcs = {(k, l): v for (k, l), v in inst.arcs.items() if l in s and (k == inst.gate or k in s)}
    return Instance(
        stops=stops,
        pois=inst.pois,
        demand=inst.demand,
        arcs=arcs,
        poi_cost={k: inst.poi_cost[k] for k in stops},
        names=inst.names,
        poi_names=inst.poi_names,
        line=inst.line,
        gate=inst.gate,
    )


def hops_from_gate(inst: Instance) -> dict[str, int]:
    out = inst.out_arcs()
    hops = {inst.gate: 0}
    q = deque([inst.gate])
    while q:
        k = q.popleft()
        for l, _, _ in out.get(k, []):
            if l not in hops:
                hops[l] = hops[k] + 1
                q.append(l)
    return hops


def shortest_time_from_gate(inst: Instance) -> dict[str, float]:
    out = inst.out_arcs()
    dist = {inst.gate: 0.0}
    pq = [(0.0, inst.gate)]
    while pq:
        dk, k = heapq.heappop(pq)
        if dk > dist.get(k, math.inf):
            continue
        for l, t, _ in out.get(k, []):
            nd = dk + t
            if nd < dist.get(l, math.inf):
                dist[l] = nd
                heapq.heappush(pq, (nd, l))
    return dist


def evaluate_route(inst: Instance, prm: Params, route: list[str]) -> dict:
    """Exact cost of a route (sequence of stops after the gate), independent of any solver.

    Lower level (All-or-Nothing): each POI demand alights at the stop of the route that
    minimises in-vehicle time from the gate + perceived time stop -> POI.
    """
    if not route:
        raise ValueError("empty route")
    if len(set(route)) != len(route):
        raise ValueError("route visits a stop twice")

    arrival, t_city, length = {}, 0.0, 0.0
    prev = inst.gate
    for k in route:
        if (prev, k) not in inst.arcs:
            raise ValueError(f"arc {prev} -> {k} does not exist")
        t, d = inst.arcs[(prev, k)]
        t_city += t
        length += d
        arrival[k] = t_city
        prev = k

    assignment, user_minutes, drops = {}, 0.0, []
    for j in inst.pois:
        best = min(
            ((prm.w_iu * arrival[k] + inst.poi_cost[k][j], k) for k in route if j in inst.poi_cost[k]),
            default=None,
        )
        if best is None:
            raise ValueError(f"POI {j} unreachable from route")
        k = best[1]
        assignment[j] = k
        user_minutes += inst.demand[j] * best[0]
        drops.append({
            "poi_id": j,
            "poi_name": inst.poi_names.get(j, j),
            "demand": inst.demand[j],
            "drop_stop_id": k,
            "drop_stop_name": inst.names.get(k, k),
            "in_vehicle_min": arrival[k],
            "stop_to_poi_min": inst.poi_cost[k][j],
            "total_perceived_min": best[0],
        })

    buses = math.ceil((prm.t_outside_h + t_city / 60 + prm.t_rest_h) * prm.frequency - 1e-9)
    c_op = buses * prm.ct * prm.t0 + prm.cd * length
    c_user = prm.vot * user_minutes / 60
    return {
        "line": inst.line,
        "city_gate": inst.gate,
        "route": list(route),
        "n_stops": len(route),
        "city_time_min": t_city,
        "length_km": length,
        "buses": buses,
        "operator_cost": c_op,
        "user_cost": c_user,
        "objective": prm.rho_operator * c_op + prm.rho_user * c_user,
        "avg_user_time_min": user_minutes / sum(inst.demand.values()),
        "arrival_min": arrival,
        "assignment": assignment,
        "poi_drop_stops": drops,
    }
