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

def filter_stops(radius):
    all_exchanges = pd.read_csv("Edges/Exchanges_with_Wait_Times.csv")
    all_exchanges = all_exchanges[
    all_exchanges["origen"].str.startswith("SB", na=False)
    & all_exchanges["dest"].notna()].copy()

    all_exchanges["geometry"] = all_exchanges["geometry"].apply(wkt.loads)
    all_exchanges = gpd.GeoDataFrame(
    all_exchanges, geometry="geometry", crs="EPSG:4326").to_crs("EPSG:25831")
    all_exchanges["length_m"] = all_exchanges.geometry.length

    self_exchanges = all_exchanges[
    all_exchanges["type"].eq("Exchange - Self")
    ].copy()

    exchanges = all_exchanges[
        all_exchanges["type"].ne("Exchange - Self")
    ].copy()

    rail_modes = {
    "IU + Bus - Metro",
    "IU + Bus - Tram",
    "IU + Bus - FGC",
    }

    rail_origins = set(
        exchanges.loc[exchanges["mode"].isin(rail_modes), "origen"]
    )

    bus_exchanges = exchanges[
    exchanges["mode"].eq("IU + Bus - Bus")
    ].copy()
    bus_exchanges["local_bus_line"] = (
        bus_exchanges["lines"].str.rsplit(" - ", n=1).str[-1]
    )

    bus_lines_per_destination = (
    bus_exchanges
    .groupby(["origen", "dest"])["local_bus_line"]
    .nunique()
    )


    bus_interchange_origins = set(
        bus_lines_per_destination[
            bus_lines_per_destination >= 4
        ].index.get_level_values("origen"))


    origin_bus_exchanges = self_exchanges[
    self_exchanges["mode"].eq("Bus - Bus")
    ].copy()
    origin_bus_exchanges["local_bus_line"] = (
        origin_bus_exchanges["lines"].str.rsplit(" - ", n=1).str[-1]
    )
    origin_bus_line_counts = (
        origin_bus_exchanges.groupby("origen")["local_bus_line"].nunique()
    )

    stop_nodes = pd.read_csv("Nodes/N-Bus-Sol.csv").dropna(
    subset=["id", "geometry"]
    ).copy()
    stop_nodes["geometry"] = stop_nodes["geometry"].map(wkt.loads)
    stop_nodes = gpd.GeoDataFrame(
        stop_nodes, geometry="geometry", crs="EPSG:4326"
    ).to_crs("EPSG:25831").set_index("id")

    all_origins = set(stop_nodes.index)
    rail_origins &= all_origins
    bus_interchange_origins &= all_origins

    keep_stops_set = set(rail_origins)

    ranked_candidates = sorted(
    all_origins - keep_stops_set,
    key=lambda stop_id: (
        stop_id in bus_interchange_origins,
        int(origin_bus_line_counts.get(stop_id, 0)),
        str(stop_id),
    ),
    reverse=True)

    for stop_id in ranked_candidates:
        if not keep_stops_set:
            keep_stops_set.add(stop_id)
            continue

        distance_to_kept = stop_nodes.loc[
            sorted(keep_stops_set), "geometry"
        ].distance(stop_nodes.at[stop_id, "geometry"]).min()

        if distance_to_kept > radius:
            keep_stops_set.add(stop_id)


    keep_stops = sorted(keep_stops_set)
    remove_stops = sorted(all_origins - keep_stops_set)
    print("Total stops:", len(all_origins))
    print("Kept stops:", len(keep_stops))
    print("Removed stops:", len(remove_stops))

    return keep_stops









def load_instance(
    line: str = DEFAULT_LINE, sample_stops: int | None = None, seed: int = 0, radius = 400
) -> Instance:
    """Load the instance of a line, or a random subset of `sample_stops` candidate stops (for testing)."""

    keep_stops = filter_stops(radius)

    cm = pd.read_csv(COST_MATRIX, dtype={"origen": str, "dest": str}).drop_duplicates()
    cm = cm[cm["origen"].isin(keep_stops) & cm["dest"].isin(keep_stops)]
    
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

    #cand = pd.read_csv(STOPS_FILE, dtype={"id": str})
    bus_sol = pd.read_csv('Nodes/N-Bus-Sol.csv')
    fgc_sol = pd.read_csv('Nodes/N-FGC-Sol.csv')
    metro_sol = pd.read_csv('Nodes/N-Metro-Sol.csv')
    tram_sol = pd.read_csv('Nodes/N-Tram-Sol.csv')
    cand = pd.concat([bus_sol, fgc_sol, metro_sol, tram_sol], ignore_index=True)
    cand = cand[cand["id"].isin(keep_stops)]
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
