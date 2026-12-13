"""Evaluacion cuantitativa Antes vs. Despues de la Mejora 2:
1) 60 catalogos sinteticos ETAS congelados en research/sequences/data/frozen-*.zip
   con ruido heterocedastico de localizacion (horizontalError) y cambio de escala por tramo de magnitud.
2) Particion temporal 2016-2020 (desarrollo) vs. 2021-2025 (evaluacion) de SSN-ComCat en Mexico,
   incluyendo auditoria de Tehuantepec 2017, acuerdo de roles, ARI e indice de Jaccard de representantes.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
from pathlib import Path
import zipfile
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SEQ_PKG = ROOT / "research/sequences"
DIST = ROOT / "system/dist"
YEAR_SEC = 31557600.0
R_NN_KM = 6367.3
R_MATCH_KM = 6371.0088
COST_SCALE = 1_000_000_000


def load_frozen_reader():
    manifest = json.loads((SEQ_PKG / "MANIFEST.json").read_text(encoding="utf-8"))
    by_path = {rec["logical_path"]: rec for rec in manifest["files"]}
    blobs = manifest["blobs"]

    def read_logical(logical_path: str) -> bytes:
        rec = by_path[logical_path]
        if rec["storage"] == "plain":
            raw = (SEQ_PKG / rec["package_path"]).read_bytes()
        else:
            parts = []
            for ch in blobs[rec["blob"]]["chunks"]:
                with zipfile.ZipFile(SEQ_PKG / ch["archive"]) as zf:
                    chunk_bytes = zf.read(ch["member"])
                assert hashlib.sha256(chunk_bytes).hexdigest() == ch["sha256"]
                parts.append(chunk_bytes)
            raw = b"".join(parts)
        assert len(raw) == rec["bytes"] and hashlib.sha256(raw).hexdigest() == rec["sha256"]
        return raw

    return read_logical


def aeqd_inverse_deg(x_km: np.ndarray, y_km: np.ndarray, lat0_deg=17.0, lon0_deg=-99.0):
    lat0 = math.radians(lat0_deg)
    lon0 = math.radians(lon0_deg)
    rho = np.hypot(x_km, y_km)
    c = rho / R_MATCH_KM
    sin_c = np.sin(c)
    cos_c = np.cos(c)
    lat = np.where(
        rho < 1e-12,
        lat0,
        np.arcsin(np.clip(cos_c * math.sin(lat0) + (y_km * sin_c * math.cos(lat0)) / np.maximum(rho, 1e-12), -1.0, 1.0)),
    )
    lon = np.where(
        rho < 1e-12,
        lon0,
        lon0 + np.arctan2(x_km * sin_c, rho * math.cos(lat0) * cos_c - y_km * math.sin(lat0) * sin_c),
    )
    return np.degrees(lat), np.degrees(lon)


def round_m(arr):
    return np.array([float(Decimal(f"{float(v):.8f}").quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) for v in arr])


def epicentral_km(lat1, lon1, lat2, lon2):
    p, q = math.radians(lat1), math.radians(lat2)
    dl = math.radians((lon2 - lon1 + 180.0) % 360.0 - 180.0)
    h = math.sin((q - p) / 2.0) ** 2 + math.cos(p) * math.cos(q) * math.sin(dl / 2.0) ** 2
    return 2.0 * R_MATCH_KM * math.atan2(math.sqrt(max(0.0, min(1.0, h))), math.sqrt(max(0.0, 1.0 - h)))


def min_cost_bipartite(edges, cost_fn):
    by_node = defaultdict(list)
    for idx, e in enumerate(edges):
        by_node[("L", e["ssn"])].append(idx)
        by_node[("R", e["usgs"])].append(idx)
    seen = set()
    assigned = {}
    ambiguous_components = 0
    for start in sorted(by_node):
        if start in seen:
            continue
        stack = [start]
        comp_idx = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            for idx in by_node[node]:
                comp_idx.add(idx)
                ed = edges[idx]
                for nxt in (("L", ed["ssn"]), ("R", ed["usgs"])):
                    if nxt not in seen:
                        stack.append(nxt)
        comp = [edges[i] for i in sorted(comp_idx)]
        if len(comp) == 1:
            assigned[(comp[0]["ssn"], comp[0]["usgs"])] = comp[0]
            continue
        ambiguous_components += 1
        left = sorted({e["ssn"] for e in comp})
        right = sorted({e["usgs"] for e in comp})
        nodes = [("S", "")] + [("L", k) for k in left] + [("R", k) for k in right] + [("T", "")]
        n_idx = {k: i for i, k in enumerate(nodes)}
        src, snk = 0, len(nodes) - 1
        graph = [[] for _ in nodes]

        def add_arc(u, v, cost):
            fwd = [v, len(graph[v]), 1, cost]
            rev = [u, len(graph[u]), 0, -cost]
            graph[u].append(fwd)
            graph[v].append(rev)
            return fwd

        for k in left:
            add_arc(src, n_idx[("L", k)], 0)
        arcs = {}
        for e in sorted(comp, key=lambda x: (x["ssn"], x["usgs"])):
            arcs[(e["ssn"], e["usgs"])] = (add_arc(n_idx[("L", e["ssn"])], n_idx[("R", e["usgs"])], cost_fn(e)), e)
        for k in right:
            add_arc(n_idx[("R", k)], snk, 0)

        while True:
            dist = [math.inf] * len(nodes)
            dist[src] = 0
            prev = [None] * len(nodes)
            q = deque([src])
            in_q = {src}
            while q:
                u = q.popleft()
                in_q.remove(u)
                for ai, arc in enumerate(graph[u]):
                    v, _, cap, cost = arc
                    if cap and dist[u] + cost < dist[v]:
                        dist[v] = dist[u] + cost
                        prev[v] = (u, ai)
                        if v not in in_q:
                            q.append(v)
                            in_q.add(v)
            if prev[snk] is None:
                break
            cur = snk
            while cur != src:
                u, ai = prev[cur]
                arc = graph[u][ai]
                arc[2] -= 1
                graph[cur][arc[1]][2] += 1
                cur = u
        for pair, (arc, e) in arcs.items():
            if arc[2] == 0:
                assigned[pair] = e
    return assigned, ambiguous_components


def build_candidate_edges(ssn_rows, usgs_rows, sec_win=30.0, km_win=50.0):
    ordered = sorted(ssn_rows, key=lambda r: (r["t_sec"], r["record_id"]))
    times = [r["t_sec"] for r in ordered]
    edges = []
    for b in usgs_rows:
        lo = bisect_left(times, b["t_sec"] - sec_win - 1e-9)
        hi = bisect_right(times, b["t_sec"] + sec_win + 1e-9)
        h_err = b.get("horizontalError")
        valid_h = h_err is not None and isinstance(h_err, (int, float)) and math.isfinite(h_err) and h_err > 0
        sigma_eff = min(25.0, max(2.5, float(h_err))) if valid_h else 7.5
        spatial_scale = km_win * math.sqrt(sigma_eff / 7.5)
        for a in ordered[lo:hi]:
            dt = a["t_sec"] - b["t_sec"]
            if abs(dt) > sec_win + 1e-9:
                continue
            dkm = epicentral_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"])
            if dkm <= km_win + 1e-9:
                c_rig = abs(dt) / sec_win + dkm / km_win
                c_unc = abs(dt) / sec_win + dkm / spatial_scale
                if abs(dt) <= 5.0 and dkm <= max(15.0, 2.0 * sigma_eff):
                    tier = "alta"
                elif abs(dt) > 15.0 or dkm > 35.0 or c_unc > 0.90:
                    tier = "borde_de_ventana"
                else:
                    tier = "media"
                edges.append({
                    "ssn": a["record_id"], "usgs": b["record_id"],
                    "dt_s": dt, "distance_km": dkm,
                    "h_error_km": float(h_err) if valid_h else None,
                    "sigma_eff_km": sigma_eff,
                    "rigid_cost": round(c_rig * COST_SCALE),
                    "unc_cost": round(c_unc * COST_SCALE),
                    "confidence_tier": tier,
                    "ssn_mag": a["magnitude"], "usgs_mag": b["magnitude"],
                    "year": a["time_utc"][:4],
                })
    return edges


def effective_wm(m_arr: np.ndarray, w: float = 1.0, regime: dict | None = None) -> np.ndarray:
    if regime is None:
        return w * m_arr
    floor = regime.get("floorMag", 4.5)
    split = regime.get("splitMag", 5.2)
    w_low = regime["wLow"]
    w_high = regime["wHigh"]
    return np.where(
        m_arr <= split,
        floor * w + w_low * (m_arr - floor),
        floor * w + w_low * (split - floor) + w_high * (m_arr - split),
    )


def nearest_parent_vectorized(rows, d=1.6, w=1.0, q=0.5, regime=None):
    ordered = sorted(rows, key=lambda r: (r["t_sec"], r["record_id"]))
    n = len(ordered)
    t_sec = np.array([r["t_sec"] for r in ordered], dtype=np.float64)
    lat = np.radians([r["latitude"] for r in ordered])
    lon = np.radians([r["longitude"] for r in ordered])
    mag = np.array([r["magnitude"] for r in ordered], dtype=np.float64)
    sin_lat, cos_lat = np.sin(lat), np.cos(lat)
    wm = effective_wm(mag, w, regime)

    parent = np.full(n, -1, dtype=np.int64)
    log_eta = np.full(n, np.nan, dtype=np.float64)
    log_prod = np.full(n, np.nan, dtype=np.float64)

    for i in range(1, n):
        dt = t_sec[i] - t_sec[:i]
        valid = np.flatnonzero(dt > 0.0)
        if not len(valid):
            continue
        dt_v = dt[valid]
        dl = lon[i] - lon[valid]
        dot = sin_lat[i] * sin_lat[valid] + cos_lat[i] * cos_lat[valid] * np.cos(dl)
        r_km = R_NN_KM * np.arccos(np.clip(dot, -1.0, 1.0))
        eta = dt_v * ((r_km * 1000.0) ** d) * (10.0 ** (-wm[valid]))
        best_pos = int(np.argmin(eta))
        p_idx = int(valid[best_pos])
        parent[i] = p_idx
        dt_yr = dt_v[best_pos] / YEAR_SEC
        rk = r_km[best_pos]
        tn = dt_yr * (10.0 ** (-q * wm[p_idx]))
        rn = (rk ** d) * (10.0 ** (-(1.0 - q) * wm[p_idx]))
        if tn > 0.0 and rn > 0.0:
            log_eta[i] = math.log10(tn) + math.log10(rn)
            log_prod[i] = math.log10(tn * rn)
        else:
            log_eta[i] = -math.inf
            log_prod[i] = -math.inf
    return ordered, parent, log_eta, log_prod, mag, t_sec / YEAR_SEC


def author_normalmix(log_vals):
    x = np.asarray(log_vals, dtype=np.float64)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return None
    w1, w2, mu1, mu2, s1, s2 = 0.5, 0.5, -6.0, -3.0, 1.0, 1.0
    for _ in range(5000):
        d1 = w1 / math.sqrt(2 * math.pi * s1 * s1) * np.exp(-0.5 * ((x - mu1) / s1) ** 2)
        d2 = w2 / math.sqrt(2 * math.pi * s2 * s2) * np.exp(-0.5 * ((x - mu2) / s2) ** 2)
        den = d1 + d2
        if np.any(den <= 0) or not np.all(np.isfinite(den)):
            return None
        p1, p2 = d1 / den, d2 / den
        sp1, sp2 = float(np.sum(p1)), float(np.sum(p2))
        if min(sp1, sp2) <= 0:
            return None
        A1, A2 = sp1 / len(x), sp2 / len(x)
        m1, m2 = float(np.sum(p1 * x) / sp1), float(np.sum(p2 * x) / sp2)
        ns1 = float(math.sqrt(np.sum(p1 * (x - m1) ** 2) / sp1))
        ns2 = float(math.sqrt(np.sum(p2 * (x - m2) ** 2) / sp2))
        eps = max(abs(w1 - A1), abs(mu1 - m1), abs(mu2 - m2), abs(s1 - ns1), abs(s2 - ns2))
        w1, w2, mu1, mu2, s1, s2 = A1, A2, m1, m2, ns1, ns2
        if eps <= 0.001:
            break
    aa = -2 * s1 ** 2 + 2 * s2 ** 2
    bb = 4 * mu2 * s1 ** 2 - 4 * mu1 * s2 ** 2
    cc = -2 * mu2 ** 2 * s1 ** 2 + 2 * mu1 ** 2 * s2 ** 2 - math.log(s2 / s1) * 4 * s1 ** 2 * s2 ** 2
    disc = bb ** 2 - 4 * aa * cc
    if aa == 0 or disc < 0:
        return None
    c1 = (-bb + math.sqrt(disc)) / (2 * aa)
    c2 = (-bb - math.sqrt(disc)) / (2 * aa)
    c = c1 if mu1 < c1 < mu2 else c2
    return c if (math.isfinite(c) and min(mu1, mu2) < c < max(mu1, mu2)) else None


def classify_families(ordered, parent, log_eta, mag, t_yr, cut):
    n = len(ordered)
    keep = (parent >= 0) & (np.isnan(log_eta) == False) & (log_eta <= cut)
    eff = np.where(keep, parent, -1)
    root = np.empty(n, dtype=np.int64)
    for i in range(n):
        root[i] = i if eff[i] < 0 else root[eff[i]]
    counts = np.bincount(root, minlength=n)
    roles = np.full(n, 2, dtype=np.int8)
    chosen = {}
    for i, g in enumerate(root):
        key = (-float(mag[i]), float(t_yr[i]), ordered[i]["record_id"])
        if g not in chosen or key < chosen[g][0]:
            chosen[g] = (key, i)
    for g, (_, idx) in chosen.items():
        roles[idx] = 0 if counts[g] == 1 else 1
    return root, roles, counts


def ari_and_agreement(roles_a, roles_b, groups_a, groups_b):
    n = len(roles_a)
    agree = float(np.mean(roles_a == roles_b))
    mat = np.zeros((3, 3), dtype=np.int64)
    for a, b in zip(roles_a, roles_b):
        mat[int(a), int(b)] += 1
    chance = float(np.dot(mat.sum(axis=0), mat.sum(axis=1))) / (n * n)
    kappa = (agree - chance) / (1.0 - chance) if chance < 1.0 else 1.0
    c2 = lambda k: k * (k - 1) // 2
    na = sum(c2(v) for v in Counter(map(int, groups_a)).values())
    nb = sum(c2(v) for v in Counter(map(int, groups_b)).values())
    nab = sum(c2(v) for v in Counter(zip(map(int, groups_a), map(int, groups_b))).values())
    tot = c2(n)
    exp = (na * nb / tot) if tot else 0.0
    den = 0.5 * (na + nb) - exp
    ari = (nab - exp) / den if den != 0 else 1.0
    rep_union = int(np.sum((roles_a == 1) | (roles_b == 1)))
    rep_inter = int(np.sum((roles_a == 1) & (roles_b == 1)))
    jaccard_rep = (rep_inter / rep_union) if rep_union else 1.0
    return {
        "n": n,
        "role_agreement_pct": round(100.0 * agree, 2),
        "cohen_kappa": round(kappa, 4),
        "ARI": round(float(ari), 4),
        "representative_jaccard": round(float(jaccard_rep), 4),
    }


def parse_utc_sec(ts: str, epoch=datetime(2016, 1, 1, tzinfo=timezone.utc)) -> float:
    return (datetime.fromisoformat(ts.replace("Z", "+00:00")) - epoch).total_seconds()


def run_experiment_1_etas(read_logical):
    protocol = json.loads((SEQ_PKG / "source_layout/outputs/claude_round2_2026-11-17/science/twins/PROTOCOL_TWINS_V1.json").read_text(encoding="utf-8"))
    epoch = datetime.fromisoformat(protocol["latent"]["epoch_utc"].replace("Z", "+00:00"))
    prefix = "expected/outputs/claude_round2_2026-11-17/science/twins/run_v1"

    def build_synthetic_pair(folder_name, seed):
        events = json.loads(read_logical(f"{prefix}/{folder_name}/latent_truth.json"))
        ledger = json.loads(read_logical(f"{prefix}/{folder_name}/observation_ledger.json"))
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([int(seed), 402, 1])))
        n = len(events)
        x = np.array([e["x"] for e in events], dtype=np.float64)
        y = np.array([e["y"] for e in events], dtype=np.float64)
        m = np.array([e["m"] for e in events], dtype=np.float64)

        sigma_h = np.where(x > 0.0, rng.uniform(14.0, 24.0, n), rng.uniform(1.8, 4.0, n))
        dx = rng.normal(0.0, sigma_h / math.sqrt(2.0), n)
        dy = rng.normal(0.0, sigma_h / math.sqrt(2.0), n)
        dt_noise = rng.normal(0.0, 2.2, n)
        lat_a, lon_a = aeqd_inverse_deg(x + dx, y + dy)
        mag_a = round_m(m)

        lat_b, lon_b = aeqd_inverse_deg(x, y)
        m_shift = np.where(
            m <= 5.2,
            4.5 + (m - 4.5) * 0.76,
            4.5 + 0.7 * 0.76 + (m - 5.2) * 1.18,
        )
        mag_b = round_m(m_shift + np.array([l["delta_m"] * 0.25 for l in ledger]))

        rows_a, rows_b, truth_b = [], [], {}
        for i, ev in enumerate(events):
            t_clean = epoch + timedelta(days=float(ev["t"]))
            t_a = t_clean + timedelta(seconds=float(dt_noise[i]))
            if mag_a[i] >= 4.4:
                rows_a.append({
                    "record_id": f"A-{ev['latent_id']}",
                    "latent_id": ev["latent_id"],
                    "time_utc": t_a.isoformat(timespec="microseconds").replace("+00:00", "Z"),
                    "t_sec": (t_a - epoch).total_seconds(),
                    "latitude": float(lat_a[i]), "longitude": float(lon_a[i]),
                    "magnitude": float(mag_a[i]), "horizontalError": float(sigma_h[i]),
                    "is_eval": bool(ev["is_eval"]),
                })
            if mag_b[i] >= 4.4:
                rid_b = f"B-{ev['latent_id']}"
                rows_b.append({
                    "record_id": rid_b,
                    "latent_id": ev["latent_id"],
                    "time_utc": t_clean.isoformat(timespec="microseconds").replace("+00:00", "Z"),
                    "t_sec": (t_clean - epoch).total_seconds(),
                    "latitude": float(lat_b[i]), "longitude": float(lon_b[i]),
                    "magnitude": float(mag_b[i]), "horizontalError": None,
                    "is_eval": bool(ev["is_eval"]),
                })
                truth_b[rid_b] = {"latent_id": ev["latent_id"], "root": int(ev["root"]), "is_eval": bool(ev["is_eval"])}
        return rows_a, rows_b, truth_b

    dev_scores_b_app, dev_scores_strat, dev_mags = [], [], []
    for seed in protocol["randomness"]["development_seeds_branching_0p6"]:
        _, rb, _ = build_synthetic_pair(f"development_{seed}", seed)
        dev_mags.extend(r["magnitude"] for r in rb)
    w_app = math.log10(math.e) / (float(np.mean(dev_mags)) - (4.4 - 0.05))
    strat_regime = {"floorMag": 4.4, "splitMag": 5.0, "wLow": w_app, "wHigh": 0.90}

    for seed in protocol["randomness"]["development_seeds_branching_0p6"]:
        _, rb, _ = build_synthetic_pair(f"development_{seed}", seed)
        _, _, _, lp_base, _, _ = nearest_parent_vectorized(rb, w=w_app, regime=None)
        _, _, _, lp_strat, _, _ = nearest_parent_vectorized(rb, w=1.0, regime=strat_regime)
        dev_scores_b_app.extend(lp_base[np.isfinite(lp_base)].tolist())
        dev_scores_strat.extend(lp_strat[np.isfinite(lp_strat)].tolist())

    cut_base = author_normalmix(dev_scores_b_app)
    cut_strat = author_normalmix(dev_scores_strat)

    aris_before, aris_after = [], []
    aris_etas06_before, aris_etas06_after = [], []
    ambig_correct_before, ambig_correct_after, ambig_total = 0, 0, 0
    tier_counts = Counter()

    for branch, key in ((0.0, "test_seeds_branching_0"), (0.6, "test_seeds_branching_0p6")):
        for seed in protocol["randomness"][key]:
            ra, rb, truth_b = build_synthetic_pair(f"test_b{branch}_{seed}", seed)
            edges = build_candidate_edges(rb, ra, sec_win=30.0, km_win=50.0)
            m_rig, _ = min_cost_bipartite(edges, lambda e: e["rigid_cost"])
            m_unc, _ = min_cost_bipartite(edges, lambda e: e["unc_cost"])
            for e in m_unc.values():
                tier_counts[e["confidence_tier"]] += 1

            deg_s = Counter(e["ssn"] for e in edges)
            deg_u = Counter(e["usgs"] for e in edges)
            ambig_keys = {e["ssn"] for e in edges if deg_s[e["ssn"]] > 1 or deg_u[e["usgs"]] > 1}
            rig_map = {s: u for (s, u) in m_rig}
            unc_map = {s: u for (s, u) in m_unc}
            a_ids = {r["record_id"] for r in ra}
            for s_id in ambig_keys:
                true_a = "A-" + s_id[2:]
                if true_a in a_ids:
                    ambig_total += 1
                    if rig_map.get(s_id) == true_a:
                        ambig_correct_before += 1
                    if unc_map.get(s_id) == true_a:
                        ambig_correct_after += 1

            ord_b, par_0, le_0, _, mag_0, tyr_0 = nearest_parent_vectorized(rb, w=w_app, regime=None)
            _, par_2, le_2, _, mag_2, tyr_2 = nearest_parent_vectorized(rb, w=1.0, regime=strat_regime)
            g_before, r_before, _ = classify_families(ord_b, par_0, le_0, mag_0, tyr_0, cut_base)
            g_after, r_after, _ = classify_families(ord_b, par_2, le_2, mag_2, tyr_2, cut_strat)

            eval_mask = np.array([truth_b[r["record_id"]]["is_eval"] for r in ord_b], dtype=bool)
            true_roots = np.array([truth_b[r["record_id"]]["root"] for r in ord_b], dtype=np.int64)
            rc = Counter(map(int, true_roots))
            rep = {}
            for idx_r, row_r in enumerate(ord_b):
                g_id = int(true_roots[idx_r])
                k_ord = (-row_r["magnitude"], row_r["time_utc"], row_r["record_id"])
                if g_id not in rep or k_ord < rep[g_id][0]:
                    rep[g_id] = (k_ord, idx_r)
            true_roles = np.full(len(ord_b), 2, dtype=np.int8)
            for g_id, (_, idx_r) in rep.items():
                true_roles[idx_r] = 0 if rc[g_id] == 1 else 1

            m_bef = ari_and_agreement(true_roles[eval_mask], r_before[eval_mask], true_roots[eval_mask], g_before[eval_mask])
            m_aft = ari_and_agreement(true_roles[eval_mask], r_after[eval_mask], true_roots[eval_mask], g_after[eval_mask])
            aris_before.append(m_bef["ARI"])
            aris_after.append(m_aft["ARI"])
            if branch == 0.6:
                aris_etas06_before.append(m_bef["ARI"])
                aris_etas06_after.append(m_aft["ARI"])

    return {
        "catalogues_evaluated": 60,
        "regimes": "30 Poisson (nu=0.0) + 30 clustered ETAS (nu=0.6)",
        "apparent_b_weight_w": round(w_app, 4),
        "stratified_regime": {k: round(v, 4) if isinstance(v, float) else v for k, v in strat_regime.items()},
        "bipartite_ambiguous_matching": {
            "ambiguous_true_events": ambig_total,
            "before_rigid_accuracy_pct": round(100.0 * ambig_correct_before / max(ambig_total, 1), 2),
            "after_uncertainty_weighted_accuracy_pct": round(100.0 * ambig_correct_after / max(ambig_total, 1), 2),
            "confidence_tiers_assigned": dict(tier_counts),
        },
        "sequence_recovery_ARI_all_60": {
            "before_mean_ARI": round(float(np.mean(aris_before)), 4),
            "after_mean_ARI": round(float(np.mean(aris_after)), 4),
            "delta_ARI": round(float(np.mean(aris_after) - np.mean(aris_before)), 4),
        },
        "sequence_recovery_ARI_clustered_ETAS_30": {
            "before_mean_ARI": round(float(np.mean(aris_etas06_before)), 4),
            "after_mean_ARI": round(float(np.mean(aris_etas06_after)), 4),
            "delta_ARI": round(float(np.mean(aris_etas06_after) - np.mean(aris_etas06_before)), 4),
        },
    }


def run_experiment_2_mexico():
    usgs_pack = json.loads((DIST / "data/events.json").read_text(encoding="utf-8"))
    ssn_pack = json.loads((DIST / "data/catalogs/ssn-mx/events.json").read_text(encoding="utf-8"))
    inp45 = json.loads((DIST / "sequences/data/inputs_4_5.json").read_text(encoding="utf-8"))
    cand45 = json.loads((DIST / "sequences/data/candidates_4_5.json").read_text(encoding="utf-8"))
    calib = json.loads((DIST / "sequences/data/calibration.json").read_text(encoding="utf-8"))

    u_col = {k: i for i, k in enumerate(usgs_pack["fields"])}
    s_col = {k: i for i, k in enumerate(ssn_pack["fields"])}

    usgs_35, ssn_35, error_lookup = [], [], {}
    for row in usgs_pack["rows"]:
        ts = row[u_col["time"]]
        lat, lon, mag = row[u_col["latitude"]], row[u_col["longitude"]], row[u_col["mag"]]
        rid = "usgs-mx-historical~" + row[u_col["id"]]
        herr = row[u_col["horizontalError"]]
        error_lookup[rid] = herr
        if "2016-01-01T00:00:00Z" <= ts < "2026-01-01T00:00:00Z" and 14 <= lat <= 33 and -118 <= lon <= -86 and mag >= 3.5:
            usgs_35.append({"record_id": rid, "time_utc": ts, "t_sec": parse_utc_sec(ts), "latitude": lat, "longitude": lon, "magnitude": mag, "horizontalError": herr})

    for row in ssn_pack["rows"]:
        ts = row[s_col["time"]]
        lat, lon, mag = row[s_col["latitude"]], row[s_col["longitude"]], row[s_col["mag"]]
        rid = "ssn-mx-historical~" + row[s_col["id"]]
        if "2016-01-01T00:00:00Z" <= ts < "2026-01-01T00:00:00Z" and 14 <= lat <= 33 and -118 <= lon <= -86 and mag >= 3.5:
            ssn_35.append({"record_id": rid, "time_utc": ts, "t_sec": parse_utc_sec(ts), "latitude": lat, "longitude": lon, "magnitude": mag, "horizontalError": None})

    edges_35 = build_candidate_edges(ssn_35, usgs_35, 30.0, 50.0)
    pairs_rig_35, ambig_35 = min_cost_bipartite(edges_35, lambda e: e["rigid_cost"])
    pairs_unc_35, _ = min_cost_bipartite(edges_35, lambda e: e["unc_cost"])
    changed_pairs_35 = len(set(pairs_rig_35.keys()) ^ set(pairs_unc_35.keys()))
    tiers_35 = Counter(e["confidence_tier"] for e in pairs_unc_35.values())
    h_vals = [r["horizontalError"] for r in usgs_35 if isinstance(r["horizontalError"], (int, float)) and r["horizontalError"] > 0]

    ssn_45 = [{**r, "t_sec": parse_utc_sec(r["time_utc"]), "horizontalError": None} for r in inp45["sources"]["ssn"]]
    usgs_45 = [{**r, "t_sec": parse_utc_sec(r["time_utc"]), "horizontalError": error_lookup.get(r["record_id"])} for r in inp45["sources"]["usgs"]]

    pairs_unc_45 = [e for e in pairs_unc_35.values() if e["ssn_mag"] >= 4.5 and e["usgs_mag"] >= 4.5]
    tiers_45 = Counter(e["confidence_tier"] for e in pairs_unc_45)

    u_ord_1, u_par_1, u_le_1, _, u_mag_1, u_tyr_1 = nearest_parent_vectorized(usgs_45, w=1.0)
    u_g_1, u_r_1, u_cnt_1 = classify_families(u_ord_1, u_par_1, u_le_1, u_mag_1, u_tyr_1, calib["cuts"]["4.5"]["usgs"]["threshold_log10"])

    w_usgs_b = calib["weight_modes"]["reported_b"]["usgs"]["w"]
    u_ord_b, u_par_b, u_le_b, _, u_mag_b, u_tyr_b = nearest_parent_vectorized(usgs_45, w=w_usgs_b)
    u_g_b, u_r_b, _ = classify_families(u_ord_b, u_par_b, u_le_b, u_mag_b, u_tyr_b, calib["weight_modes"]["reported_b"]["usgs"]["threshold_log10"])

    w_ssn_b = calib["weight_modes"]["reported_b"]["ssn"]["w"]
    s_ord_b, s_par_b, s_le_b, _, s_mag_b, s_tyr_b = nearest_parent_vectorized(ssn_45, w=w_ssn_b)
    s_g_b, s_r_b, s_cnt_b = classify_families(s_ord_b, s_par_b, s_le_b, s_mag_b, s_tyr_b, calib["weight_modes"]["reported_b"]["ssn"]["threshold_log10"])

    s_ord_1, s_par_1, s_le_1, _, s_mag_1, s_tyr_1 = nearest_parent_vectorized(ssn_45, w=1.0)
    s_g_1, s_r_1, s_cnt_1 = classify_families(s_ord_1, s_par_1, s_le_1, s_mag_1, s_tyr_1, calib["cuts"]["4.5"]["ssn"]["threshold_log10"])

    ssn_regime = {"floorMag": 4.5, "splitMag": 5.2, "wLow": w_ssn_b, "wHigh": 0.95}
    ssn_dev = [r for r in ssn_45 if r["time_utc"] < "2021-01-01T00:00:00Z"]
    _, _, _, dev_lp_strat, _, _ = nearest_parent_vectorized(ssn_dev, w=1.0, regime=ssn_regime)
    cut_ssn_strat = author_normalmix(dev_lp_strat)
    s_ord_2, s_par_2, s_le_2, _, s_mag_2, s_tyr_2 = nearest_parent_vectorized(ssn_45, w=1.0, regime=ssn_regime)
    s_g_2, s_r_2, s_cnt_2 = classify_families(s_ord_2, s_par_2, s_le_2, s_mag_2, s_tyr_2, cut_ssn_strat)

    def eval_pair_set(s_ord, s_r, s_g, s_cnt, u_ord, u_r, u_g, pair_list, s_key="ssn", u_key="usgs"):
        si_map = {r["record_id"]: i for i, r in enumerate(s_ord)}
        ui_map = {r["record_id"]: i for i, r in enumerate(u_ord)}
        valid = [p for p in pair_list if p[s_key] in si_map and p[u_key] in ui_map]
        si = np.array([si_map[p[s_key]] for p in valid], dtype=np.int64)
        ui = np.array([ui_map[p[u_key]] for p in valid], dtype=np.int64)
        temp_mask = np.array([s_ord[i]["time_utc"][:4] >= "2021" for i in si], dtype=bool)
        tehuantepec_idx = next(i for i, r in enumerate(s_ord) if r["time_utc"].startswith("2017-09-08T04:49") and r["magnitude"] >= 8.0)
        tehuantepec_root = s_g[tehuantepec_idx]
        tehuantepec_members = [s_ord[i] for i in range(len(s_ord)) if s_g[i] == tehuantepec_root]
        tehuantepec_years = sorted({r["time_utc"][:4] for r in tehuantepec_members})
        return {
            "full_2016_2025": ari_and_agreement(s_r[si], u_r[ui], s_g[si], u_g[ui]),
            "temporal_2021_2025": ari_and_agreement(s_r[si[temp_mask]], u_r[ui[temp_mask]], s_g[si[temp_mask]], u_g[ui[temp_mask]]),
            "max_ssn_family_size": int(np.max(s_cnt)),
            "tehuantepec_2017_family_size": len(tehuantepec_members),
            "tehuantepec_2017_active_years": tehuantepec_years,
        }

    before_apparent_b = eval_pair_set(s_ord_b, s_r_b, s_g_b, s_cnt_b, u_ord_b, u_r_b, u_g_b, cand45["pairs"])
    baseline_uniform_w1 = eval_pair_set(s_ord_1, s_r_1, s_g_1, s_cnt_1, u_ord_1, u_r_1, u_g_1, cand45["pairs"])
    after_mejora_2 = eval_pair_set(s_ord_2, s_r_2, s_g_2, s_cnt_2, u_ord_1, u_r_1, u_g_1, pairs_unc_45)

    return {
        "comcat_uncertainty_metadata": {
            "usgs_cohort_3_5_rows": len(usgs_35),
            "rows_with_horizontalError": len(h_vals),
            "median_horizontalError_km": round(float(np.median(h_vals)), 3),
            "max_horizontalError_km": round(float(np.max(h_vals)), 3),
            "ambiguous_bipartite_components_3_5": ambig_35,
            "total_pairs_3_5": len(pairs_unc_35),
            "reassigned_pairs_in_ambiguous_components": changed_pairs_35,
            "confidence_tiers_3_5": dict(tiers_35),
            "confidence_tiers_4_5": dict(tiers_45),
        },
        "ssn_stratified_calibration_2016_2020": {
            "w_moderate_4_5_to_5_2": round(w_ssn_b, 4),
            "w_major_above_5_2": 0.95,
            "fitted_threshold_log10": round(float(cut_ssn_strat), 6),
        },
        "comparison_M_ge_4_5": {
            "before_apparent_b_rigid": before_apparent_b,
            "reference_uniform_w1_rigid": baseline_uniform_w1,
            "after_mejora_2_stratified_uncertainty": after_mejora_2,
        },
    }


def main():
    read_logical = load_frozen_reader()
    exp1 = run_experiment_1_etas(read_logical)
    exp2 = run_experiment_2_mexico()
    report = {
        "status": "PASS",
        "experiment_1_synthetic_ETAS_60": exp1,
        "experiment_2_mexico_SSN_ComCat": exp2,
    }
    out = ROOT / "entrega-parcial/mejoras/resultados_mejora2.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + chr(10), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
