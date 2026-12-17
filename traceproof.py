#!/usr/bin/env python3
"""
TraceProof AI - verified data reconciliation engine (single-file MVP)
=====================================================================

What it does
------------
Compares a SOURCE dataset (e.g. sales system) with a TARGET dataset
(e.g. finance ledger) and:

  1. detects discrepancies (missing / extra / duplicate rows, amount and date mismatches)
  2. generates hypotheses about WHY they differ (plugin registry)
  3. tests every hypothesis as a counterfactual on an isolated copy of the target
  4. verifies each fix against independent constraints (no collateral damage,
     confidence threshold, monthly totals not worse)
  5. applies only the minimal verified repairs, greedily, step by step
  6. ABSTAINS (reports "unexplained") when evidence is insufficient

Install (low-spec PC friendly, CPU only):
    pip install pandas numpy duckdb
    pip install plotly          # optional, only for the chart in the HTML report

Usage:
    python traceproof.py demo                       # synthetic data + full run
    python traceproof.py benchmark --runs 5         # accuracy on injected errors
    python traceproof.py analyze --source a.csv --target b.csv \
        --key order_id --date order_date --amount amount

Outputs (folder given by --out, default ./traceproof_out):
    report.html, report.json, repaired_target.csv, unexplained_issues.csv
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

try:
    import duckdb
    import numpy as np
    import pandas as pd
except ImportError as exc:  # pragma: no cover
    sys.exit(f"Missing package ({exc.name}). Run:  pip install pandas numpy duckdb")

# Internal standard column names (user columns are renamed to these on load)
KEY, DATE, AMT = "rec_id", "rec_date", "rec_amount"


# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
@dataclass
class Config:
    tol: float = 0.01               # amount tolerance when comparing
    min_support: int = 15           # min affected rows needed as evidence
    min_confidence: float = 0.80    # repair must reach this confidence
    max_steps: int = 10             # max repairs per investigation
    max_scope_cardinality: int = 12  # categorical columns with <= N values are scopes
    gap_slack: float = 0.01         # allowed worsening of monthly-total gap (1%)


# ----------------------------------------------------------------------------
# Data loading / preparation
# ----------------------------------------------------------------------------
def prepare(df: pd.DataFrame, cols: dict, label: str) -> pd.DataFrame:
    """Rename to standard columns, clean types, drop unusable rows."""
    missing = [c for c in (cols["key"], cols["date"], cols["amount"]) if c not in df.columns]
    if missing:
        raise ValueError(
            f"[{label}] column(s) not found: {missing}. "
            f"Available: {list(df.columns)}"
        )
    df = df.rename(columns={cols["key"]: KEY, cols["date"]: DATE, cols["amount"]: AMT}).copy()
    n0 = len(df)
    df[DATE] = pd.to_datetime(df[DATE], errors="coerce").dt.normalize()
    df[AMT] = pd.to_numeric(df[AMT], errors="coerce")
    df = df.dropna(subset=[KEY, DATE, AMT])
    if pd.api.types.is_float_dtype(df[KEY]) and (df[KEY] % 1 == 0).all():
        df[KEY] = df[KEY].astype("int64")
    df[KEY] = df[KEY].astype(str).str.strip()
    if len(df) < n0:
        print(f"  [warn] {label}: dropped {n0 - len(df)} rows with missing/invalid key, date or amount")
    if label == "source":
        dups = df.duplicated(KEY, keep="first").sum()
        if dups:
            print(f"  [warn] source has {dups} duplicate keys; keeping first occurrence")
            df = df.drop_duplicates(KEY, keep="first")
    return df.reset_index(drop=True)


# ----------------------------------------------------------------------------
# Measurement (DuckDB SQL)
# ----------------------------------------------------------------------------
@dataclass
class Metrics:
    missing_in_target: int = 0
    extra_in_target: int = 0
    amount_mismatch: int = 0
    date_mismatch: int = 0
    duplicate_rows: int = 0
    monthly_gap: float = 0.0
    total_gap: float = 0.0

    @property
    def issues(self) -> int:
        return (self.missing_in_target + self.extra_in_target + self.amount_mismatch
                + self.date_mismatch + self.duplicate_rows)

    def to_dict(self) -> dict:
        return {
            "missing_in_target": self.missing_in_target,
            "extra_in_target": self.extra_in_target,
            "amount_mismatch": self.amount_mismatch,
            "date_mismatch": self.date_mismatch,
            "duplicate_rows": self.duplicate_rows,
            "monthly_gap": round(self.monthly_gap, 2),
            "total_gap": round(self.total_gap, 2),
            "total_issues": self.issues,
        }


def evaluate(src: pd.DataFrame, tgt: pd.DataFrame, tol: float):
    """Return (Metrics, set_of_keys_that_match_perfectly). Target duplicates use first row."""
    dedup = tgt.drop_duplicates(KEY, keep="first")
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='2GB'")
        con.execute("SET threads=2")
        con.register("src", src[[KEY, DATE, AMT]])
        con.register("tgt", tgt[[KEY, DATE, AMT]])
        con.register("tgt1", dedup[[KEY, DATE, AMT]])
        both = f"s.{KEY} IS NOT NULL AND t.{KEY} IS NOT NULL"
        row = con.execute(f"""
            SELECT
              count(*) FILTER (WHERE t.{KEY} IS NULL),
              count(*) FILTER (WHERE s.{KEY} IS NULL),
              count(*) FILTER (WHERE {both} AND abs(s.{AMT} - t.{AMT}) > {tol}),
              count(*) FILTER (WHERE {both} AND s.{DATE} <> t.{DATE})
            FROM src s FULL OUTER JOIN tgt1 t ON s.{KEY} = t.{KEY}
        """).fetchone()
        gap = con.execute(f"""
            SELECT coalesce(sum(abs(coalesce(x.v, 0) - coalesce(y.v, 0))), 0)
            FROM (SELECT date_trunc('month', {DATE}) m, sum({AMT}) v FROM src GROUP BY 1) x
            FULL OUTER JOIN
                 (SELECT date_trunc('month', {DATE}) m, sum({AMT}) v FROM tgt GROUP BY 1) y
            ON x.m = y.m
        """).fetchone()[0]
        ok = con.execute(f"""
            SELECT s.{KEY} AS k FROM src s JOIN tgt1 t ON s.{KEY} = t.{KEY}
            WHERE abs(s.{AMT} - t.{AMT}) <= {tol} AND s.{DATE} = t.{DATE}
        """).fetchdf()["k"]
    finally:
        con.close()
    m = Metrics(
        missing_in_target=int(row[0]), extra_in_target=int(row[1]),
        amount_mismatch=int(row[2]), date_mismatch=int(row[3]),
        duplicate_rows=int(len(tgt) - len(dedup)),
        monthly_gap=float(gap), total_gap=float(abs(src[AMT].sum() - tgt[AMT].sum())),
    )
    return m, set(ok.tolist())


# ----------------------------------------------------------------------------
# Context shared by hypotheses
# ----------------------------------------------------------------------------
def scope_label(scope) -> str:
    return "ALL" if scope is None else f"{scope[0]}={scope[1]}"


class SourceIndex:
    """Built once from the source: attribute lookups and candidate scopes."""

    def __init__(self, A: pd.DataFrame, cfg: Config):
        self.A = A
        base = A.set_index(KEY)
        self.amount = base[AMT]
        self.cat_cols = [
            c for c in A.columns
            if c not in (KEY, DATE, AMT)
            and not pd.api.types.is_float_dtype(A[c])
            and not pd.api.types.is_datetime64_any_dtype(A[c])
            and A[c].nunique(dropna=True) <= cfg.max_scope_cardinality
        ]
        self.attr = {c: base[c] for c in self.cat_cols}
        self.scopes: list = [None]
        for c in self.cat_cols:
            for v, n in A[c].value_counts().items():
                if n >= cfg.min_support:
                    self.scopes.append((c, v))


class Context:
    """Per-step view: matched rows (source vs first target row per key)."""

    def __init__(self, idx: SourceIndex, B: pd.DataFrame, cfg: Config):
        self.idx, self.B, self.cfg = idx, B, cfg
        t = (B.drop_duplicates(KEY, keep="first")[[KEY, DATE, AMT]]
             .rename(columns={DATE: "t_date", AMT: "t_amount"}))
        self.M = idx.A.merge(t, on=KEY, how="inner")

    def sub(self, scope) -> pd.DataFrame:
        if scope is None:
            return self.M
        c, v = scope
        return self.M[self.M[c] == v]

    def mask_B(self, B: pd.DataFrame, scope) -> pd.Series:
        if scope is None:
            return pd.Series(True, index=B.index)
        c, v = scope
        return B[KEY].map(self.idx.attr[c]).eq(v)


@dataclass
class Candidate:
    hypothesis: str
    scope: object
    params: dict

    @property
    def scope_name(self) -> str:
        return scope_label(self.scope)


# ----------------------------------------------------------------------------
# Hypothesis plugin registry  (add a class + @register to add a new hypothesis)
# ----------------------------------------------------------------------------
REGISTRY: list = []


def register(cls):
    REGISTRY.append(cls())
    return cls


class Hypothesis:
    name = "base"

    def min_evidence(self, cfg: Config) -> int:
        return cfg.min_support

    def propose(self, ctx: Context) -> list:
        raise NotImplementedError

    def apply(self, B: pd.DataFrame, ctx: Context, cand: Candidate) -> pd.DataFrame:
        raise NotImplementedError

    def describe(self, cand: Candidate) -> str:
        raise NotImplementedError



@register
class DuplicateRows(Hypothesis):
    name = "DuplicateRows"

    def min_evidence(self, cfg):
        return 1

    def propose(self, ctx):
        source_keys = set(ctx.idx.A[KEY])
        eligible = ctx.B[ctx.B[KEY].isin(source_keys)]
        n = int(eligible.duplicated(keep="first").sum())

        return [Candidate(self.name, None, {"rows": n})] if n else []

    def apply(self, B, ctx, cand):
        source_keys = set(ctx.idx.A[KEY])
        eligible = B[KEY].isin(source_keys)
        duplicate_mask = eligible & B.duplicated(keep="first")

        return B.loc[~duplicate_mask].copy()

    def describe(self, cand):
        return (
            f"Target contains {cand.params['rows']} exact duplicate rows "
            "for keys present in the source. Remove repeated copies."
        )


@register
class ScaleFactor(Hypothesis):
    name = "ScaleFactor"

    def propose(self, ctx):
        cfg, out = ctx.cfg, []
        for sc in ctx.idx.scopes:
            sub = ctx.sub(sc)
            if len(sub) < cfg.min_support:
                continue
            bad = (sub["t_amount"] - sub[AMT]).abs() > cfg.tol
            if bad.sum() < cfg.min_support or bad.mean() < 0.90:
                continue
            ratio = sub["t_amount"] / sub[AMT].where(sub[AMT] != 0)
            r = ratio.median()
            if not np.isfinite(r) or r <= 0 or abs(r - 1) < 1e-3:
                continue
            if ((ratio - r).abs() <= 1e-3 * abs(r)).mean() < 0.95:
                continue
            out.append(Candidate(self.name, sc, {"ratio": round(float(r), 6)}))
        return out

    def apply(self, B, ctx, cand):
        ratio = cand.params["ratio"]

        mask = ctx.mask_B(B, cand.scope)
        src_amt = B[KEY].map(ctx.idx.amount)

        corrected_amt = (B[AMT] / ratio).round(2)

        verified = (
            mask
            & src_amt.notna()
            & ((corrected_amt - src_amt).abs() <= ctx.cfg.tol)
        )

        B.loc[verified, AMT] = corrected_amt[verified]

        return B

    def describe(self, cand):
        r = cand.params["ratio"]
        return (f"Target amounts for [{cand.scope_name}] are {r:g}x the source "
                f"(unit / currency scaling error). Divide by {r:g}.")


@register
class PrecisionLoss(Hypothesis):
    name = "PrecisionLoss"

    def propose(self, ctx):
        cfg, out = ctx.cfg, []
        for sc in ctx.idx.scopes:
            sub = ctx.sub(sc)
            if len(sub) < cfg.min_support:
                continue
            bad = (sub["t_amount"] - sub[AMT]).abs() > cfg.tol
            if bad.sum() < cfg.min_support or bad.mean() < 0.50:
                continue
            for d in (0, 1):
                match = (sub[AMT].round(d) - sub["t_amount"]).abs() <= cfg.tol
                if match.mean() >= 0.95 and (match & bad).sum() >= cfg.min_support:
                    out.append(Candidate(self.name, sc, {"decimals": d}))
                    break
        return out

    def apply(self, B, ctx, cand):
        d, tol = cand.params["decimals"], ctx.cfg.tol
        mask = ctx.mask_B(B, cand.scope)
        src_amt = B[KEY].map(ctx.idx.amount)
        fix = (mask & ((src_amt.round(d) - B[AMT]).abs() <= tol)
               & ((src_amt - B[AMT]).abs() > tol))
        B.loc[fix, AMT] = src_amt[fix]
        return B

    def describe(self, cand):
        return (f"Target amounts for [{cand.scope_name}] are rounded to "
                f"{cand.params['decimals']} decimals. Restore exact values from the source "
                f"(only where rounding explains the difference).")


@register
class DateShift(Hypothesis):
    name = "DateShift"

    def propose(self, ctx):
        cfg, out = ctx.cfg, []
        for sc in ctx.idx.scopes:
            sub = ctx.sub(sc)
            if len(sub) < cfg.min_support:
                continue
            delta = (sub["t_date"] - sub[DATE]).dt.days
            bad = delta != 0
            if bad.sum() < cfg.min_support or bad.mean() < 0.90:
                continue
            d = int(delta.mode().iloc[0])
            if d == 0 or (delta == d).mean() < 0.95:
                continue
            out.append(Candidate(self.name, sc, {"days": d}))
        return out

    def apply(self, B, ctx, cand):
        mask = ctx.mask_B(B, cand.scope)
        B.loc[mask, DATE] = B.loc[mask, DATE] - pd.Timedelta(days=cand.params["days"])
        return B

    def describe(self, cand):
        d = cand.params["days"]
        return (f"Target dates for [{cand.scope_name}] are shifted by {d:+d} day(s) "
                f"(timezone / cut-off issue). Shift them back.")


# ----------------------------------------------------------------------------
# Investigation engine
# ----------------------------------------------------------------------------
@dataclass
class Repair:
    step: int
    hypothesis: str
    scope: str
    params: dict
    description: str
    rows_changed: int
    issues_before: int
    issues_after: int
    gain: int
    gap_before: float
    gap_after: float
    collateral: int
    confidence: float
    constraints: dict
    sample_keys: list


@dataclass
class Investigation:
    source_rows: int
    target_rows: int
    initial: Metrics
    final: Metrics
    repairs: list
    rejected: list
    residual: dict
    collateral_total: int
    seconds: float
    repaired: pd.DataFrame = field(repr=False)
    unexplained: pd.DataFrame = field(repr=False)

    @property
    def verdict(self) -> str:
        if self.final.issues == 0:
            return "RECONCILED - all discrepancies explained and repaired"
        return (f"PARTIAL - {len(self.repairs)} verified repair(s) applied; "
                f"{self.final.issues} issue(s) ABSTAINED (insufficient evidence)")

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "source_rows": self.source_rows,
            "target_rows": self.target_rows,
            "initial": self.initial.to_dict(),
            "final": self.final.to_dict(),
            "repairs": [r.__dict__ for r in self.repairs],
            "rejected_hypotheses": self.rejected,
            "unexplained": {k: {"count": v["count"], "sample": v["sample"], "reason": v["reason"]}
                            for k, v in self.residual.items()},
            "collateral_damage_rows": self.collateral_total,
            "seconds": round(self.seconds, 2),
        }


def rows_changed(before: pd.DataFrame, after: pd.DataFrame) -> int:
    if len(after) < len(before):
        return int(len(before) - len(after))
    diff = ((before[AMT] - after[AMT]).abs() > 1e-9) | (before[DATE] != after[DATE])
    return int(before.loc[diff, KEY].nunique())


REASONS = {
    "missing_in_target": "In source but absent from target. No transformation can verify a missing row; check the upstream pipeline.",
    "extra_in_target": "In target but unknown to source. Possible orphan/test record; needs a human decision.",
    "amount_mismatch": "Amount differs and no systematic, verified cause explains it (looks like an isolated entry error).",
    "date_mismatch": "Date differs and no systematic, verified cause explains it.",
    "duplicate_key_rows": "Same key appears several times with different values; cannot decide which row is correct.",
    "exact_duplicate_rows": "Exact duplicate records found for an unknown source key; flagged for human review.",
}


def residual_report(A: pd.DataFrame, B: pd.DataFrame, tol: float):
    bd = B.drop_duplicates(KEY, keep="first")
    m = A[[KEY, DATE, AMT]].merge(bd[[KEY, DATE, AMT]], on=KEY, how="outer",
                                  suffixes=("", "_t"), indicator=True)
    both = m[m["_merge"] == "both"]
    cats = {
        "missing_in_target": m.loc[m["_merge"] == "left_only", KEY],
        "extra_in_target": m.loc[m["_merge"] == "right_only", KEY],
        "amount_mismatch": both.loc[(both[AMT] - both[AMT + "_t"]).abs() > tol, KEY],
        "date_mismatch": both.loc[both[DATE] != both[DATE + "_t"], KEY],
        "duplicate_key_rows": B.loc[
    B.duplicated(KEY, keep="first")
    & ~B.duplicated(keep="first"),
    KEY
],
        "exact_duplicate_rows": B.loc[
    B.duplicated(KEY, keep="first")
    & B.duplicated(keep="first"),
    KEY
],
    }
    residual, rows = {}, []
    for name, keys in cats.items():
        keys = keys.astype(str).tolist()
        if keys:
            residual[name] = {"count": len(keys), "sample": keys[:5], "reason": REASONS[name]}
            rows += [{"category": name, "key": k, "reason": REASONS[name]} for k in keys]
    df = pd.DataFrame(rows, columns=["category", "key", "reason"])
    return residual, df


def investigate(A: pd.DataFrame, B: pd.DataFrame, cfg: Config, verbose: bool = True) -> Investigation:
    t0 = time.time()
    idx = SourceIndex(A, cfg)
    work = B.copy()
    initial, ok_initial = evaluate(A, work, cfg.tol)
    cur, ok_cur = initial, ok_initial
    repairs, rejected, seen = [], [], set()

    for step in range(1, cfg.max_steps + 1):
        if cur.issues == 0:
            break
        ctx = Context(idx, work, cfg)
        valid = []
        for h in REGISTRY:
            for cand in h.propose(ctx):
                trial = h.apply(work.copy(), ctx, cand)          # isolated sandbox copy
                m2, ok2 = evaluate(A, trial, cfg.tol)
                gain = cur.issues - m2.issues
                changed = rows_changed(work, trial)
                collateral = len(ok_cur - ok2)
                precision = min(1.0, gain / changed) if changed and gain > 0 else 0.0
                need = h.min_evidence(cfg)
                support = min(1.0, gain / need) if gain > 0 else 0.0
                conf = round(precision * support, 3)
                gap_ok = m2.monthly_gap <= cur.monthly_gap + max(1.0, cfg.gap_slack * cur.monthly_gap)
                checks = {
                    "reduces_discrepancies": gain > 0,
                    "no_collateral_damage": collateral == 0,
                    "min_confidence": conf >= cfg.min_confidence,
                    "monthly_totals_not_worse": bool(gap_ok),
                }
                if all(checks.values()):
                    valid.append((gain, -changed, h, cand, trial, m2, ok2, changed,
                                  collateral, conf, checks))
                else:
                    failed = [k for k, v in checks.items() if not v]
                    sig = (cand.hypothesis, cand.scope_name, tuple(failed))
                    if sig not in seen:
                        seen.add(sig)
                        rejected.append({"step": step, "hypothesis": cand.hypothesis,
                                         "scope": cand.scope_name, "gain": gain,
                                         "confidence": conf, "failed_checks": failed})
        if not valid:
            break
        valid.sort(key=lambda v: (v[0], v[1]), reverse=True)     # max gain, then fewest rows
        gain, _, h, cand, trial, m2, ok2, changed, collateral, conf, checks = valid[0]
        sample = sorted(ok2 - ok_cur)[:5]
        if not sample and len(trial) < len(work):
            sample = work.loc[~work.index.isin(trial.index), KEY].head(5).tolist()
        repairs.append(Repair(
            step=step, hypothesis=cand.hypothesis, scope=cand.scope_name, params=cand.params,
            description=h.describe(cand), rows_changed=changed, issues_before=cur.issues,
            issues_after=m2.issues, gain=gain, gap_before=round(cur.monthly_gap, 2),
            gap_after=round(m2.monthly_gap, 2), collateral=collateral, confidence=conf,
            constraints=checks, sample_keys=[str(s) for s in sample]))
        if verbose:
            print(f"  step {step}: {cand.hypothesis:<13} scope={cand.scope_name:<14} "
                  f"issues {cur.issues} -> {m2.issues}  (confidence {conf:.2f})")
        work, cur, ok_cur = trial, m2, ok2

    residual, unexplained = residual_report(A, work, cfg.tol)
    return Investigation(
        source_rows=len(A), target_rows=len(B), initial=initial, final=cur,
        repairs=repairs, rejected=rejected, residual=residual,
        collateral_total=len(ok_initial - ok_cur), seconds=time.time() - t0,
        repaired=work.reset_index(drop=True), unexplained=unexplained)


# ----------------------------------------------------------------------------
# Reporting
# ----------------------------------------------------------------------------
def print_report(inv: Investigation) -> None:
    line = "=" * 72
    print(f"\n{line}\nTRACEPROOF AI - INVESTIGATION REPORT\n{line}")
    print(f"Source rows: {inv.source_rows:,} | Target rows: {inv.target_rows:,} | "
          f"time: {inv.seconds:.1f}s")
    print("\nDiscrepancies (before -> after):")
    a, b = inv.initial.to_dict(), inv.final.to_dict()
    for k in ("missing_in_target", "extra_in_target", "duplicate_rows",
              "amount_mismatch", "date_mismatch", "total_issues"):
        print(f"  {k:<20} {a[k]:>8,} -> {b[k]:>8,}")
    print(f"  {'monthly_gap':<20} {a['monthly_gap']:>12,.2f} -> {b['monthly_gap']:,.2f}")
    print(f"\nVERIFIED REPAIRS ({len(inv.repairs)}):")
    for r in inv.repairs:
        print(f"  [{r.step}] {r.hypothesis} / {r.scope}  confidence={r.confidence:.2f}  "
              f"rows changed={r.rows_changed:,}")
        print(f"      why : {r.description}")
        print(f"      proof: issues {r.issues_before} -> {r.issues_after}, collateral damage="
              f"{r.collateral}, monthly gap {r.gap_before:,.2f} -> {r.gap_after:,.2f}")
        print(f"      e.g. keys: {', '.join(r.sample_keys)}")
    if not inv.repairs:
        print("  (none - evidence was insufficient for any repair)")
    print(f"\nABSTAINED / UNEXPLAINED ({sum(v['count'] for v in inv.residual.values())}):")
    for name, v in inv.residual.items():
        print(f"  {name}: {v['count']:,}   e.g. {', '.join(v['sample'])}")
        print(f"      {v['reason']}")
    if not inv.residual:
        print("  (none)")
    if inv.rejected:
        print(f"\nREJECTED HYPOTHESES ({len(inv.rejected)}):")
        for r in inv.rejected[:8]:
            print(f"  step {r['step']}: {r['hypothesis']} / {r['scope']} failed {r['failed_checks']}")
    print(f"\nCollateral damage (previously-correct rows broken): {inv.collateral_total}")
    print(f"VERDICT: {inv.verdict}\n{line}")


def render_html(inv: Investigation) -> str:
    e = html.escape
    chart = ""
    try:
        import plotly.graph_objects as go  # optional
        labels = ["Start"] + [f"After {r.hypothesis}<br>[{r.scope}]" for r in inv.repairs]
        values = [inv.initial.issues] + [r.issues_after for r in inv.repairs]
        fig = go.Figure(go.Bar(x=labels, y=values, marker_color="#2f6fed"))
        fig.update_layout(title="Open discrepancies after each verified repair",
                          height=360, margin=dict(l=30, r=10, t=50, b=30))
        chart = fig.to_html(full_html=False, include_plotlyjs="cdn")
    except Exception:
        chart = "<p><i>Install plotly for the chart: pip install plotly</i></p>"

    def table(headers, rows):
        th = "".join(f"<th>{e(h)}</th>" for h in headers)
        tr = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in rows)
        return f"<table><tr>{th}</tr>{tr}</table>"

    a, b = inv.initial.to_dict(), inv.final.to_dict()
    summary = table(["Metric", "Before", "After"],
                    [[k, f"{a[k]:,}" if isinstance(a[k], int) else f"{a[k]:,.2f}",
                      f"{b[k]:,}" if isinstance(b[k], int) else f"{b[k]:,.2f}"] for k in a])
    reps = table(["#", "Hypothesis", "Scope", "Confidence", "Rows changed", "Issues", "Explanation"],
                 [[r.step, r.hypothesis, r.scope, f"{r.confidence:.2f}", f"{r.rows_changed:,}",
                   f"{r.issues_before} -> {r.issues_after}", r.description] for r in inv.repairs])
    unex = table(["Category", "Count", "Sample keys", "Why abstained"],
                 [[k, f"{v['count']:,}", ", ".join(v["sample"]), v["reason"]]
                  for k, v in inv.residual.items()])
    rej = table(["Step", "Hypothesis", "Scope", "Gain", "Confidence", "Failed checks"],
                [[r["step"], r["hypothesis"], r["scope"], r["gain"], r["confidence"],
                  ", ".join(r["failed_checks"])] for r in inv.rejected])
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>TraceProof AI Report</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:1000px;margin:30px auto;padding:0 16px;color:#1d2433}}
table{{border-collapse:collapse;width:100%;margin:10px 0 24px}}th,td{{border:1px solid #d7dce5;padding:6px 10px;text-align:left;font-size:14px}}
th{{background:#f1f4fa}}h1{{margin-bottom:0}}.verdict{{padding:12px 16px;background:#eef5ff;border-left:5px solid #2f6fed;margin:16px 0}}</style>
</head><body><h1>TraceProof AI</h1><p>Verified data reconciliation report</p>
<div class="verdict"><b>Verdict:</b> {e(inv.verdict)}<br>Collateral damage: {inv.collateral_total} rows |
Source rows: {inv.source_rows:,} | Target rows: {inv.target_rows:,}</div>
<h2>Summary</h2>{summary}{chart}
<h2>Verified repairs</h2>{reps}
<h2>Abstained (unexplained) issues</h2>{unex}
<h2>Rejected hypotheses</h2>{rej}
</body></html>"""


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    return str(o)


def write_outputs(inv: Investigation, cols: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    back = {KEY: cols["key"], DATE: cols["date"], AMT: cols["amount"]}
    inv.repaired.rename(columns=back).to_csv(out / "repaired_target.csv", index=False)
    inv.unexplained.to_csv(out / "unexplained_issues.csv", index=False)
    (out / "report.json").write_text(json.dumps(inv.to_dict(), indent=2, default=_json_default),
                                     encoding="utf-8")
    (out / "report.html").write_text(render_html(inv), encoding="utf-8")
    print(f"Saved to: {out.resolve()}  (report.html, report.json, repaired_target.csv, "
          f"unexplained_issues.csv)")


# ----------------------------------------------------------------------------
# Synthetic data + error injection (for demo and benchmark)
# ----------------------------------------------------------------------------
DEMO_COLS = {"key": "order_id", "date": "order_date", "amount": "amount"}
EXPECTED_REPAIRS = {
    ("DuplicateRows", "ALL"),
    ("ScaleFactor", "currency=USD"),
    ("PrecisionLoss", "currency=EUR"),
    ("DateShift", "region=South"),
}


def generate_demo(rows: int = 10000, seed: int = 7):
    """Return (source, target, oracle_target, truth). oracle = target after a PERFECT repair."""
    rng = np.random.default_rng(seed)
    A = pd.DataFrame({
        "order_id": np.arange(100001, 100001 + rows),
        "order_date": pd.Timestamp("2025-01-01") + pd.to_timedelta(rng.integers(0, 365, rows), unit="D"),
        "region": rng.choice(["North", "South", "East", "West"], rows),
        "currency": rng.choice(["INR", "USD", "EUR"], rows, p=[0.55, 0.30, 0.15]),
        "channel": rng.choice(["web", "store", "app"], rows),
        "amount": np.round(rng.gamma(2.5, 40, rows) + 5, 2),
    })
    # --- unfixable errors (a perfect engine must ABSTAIN on these) ---
    base = A.copy()
    n_typo = max(1, int(0.004 * rows))
    ti = rng.choice(base.index, n_typo, replace=False)
    base.loc[ti, "amount"] = (base.loc[ti, "amount"] * rng.uniform(0.5, 1.5, n_typo)).round(2)
    n_missing = int(0.008 * rows)
    base = base.drop(rng.choice(base.index, n_missing, replace=False))
    n_extra = max(1, int(0.004 * rows))
    extra = A.sample(n_extra, random_state=seed).copy()
    extra["order_id"] = np.arange(900001, 900001 + n_extra)
    base = pd.concat([base, extra], ignore_index=True)
    oracle = base.copy()
    # --- fixable, systematic errors ---
    B = base.copy()
    m = B["currency"] == "USD"
    B.loc[m, "amount"] = (B.loc[m, "amount"] * 83).round(2)
    m = B["currency"] == "EUR"
    B.loc[m, "amount"] = B.loc[m, "amount"].round(0)
    m = B["region"] == "South"
    B.loc[m, "order_date"] = B.loc[m, "order_date"] + pd.Timedelta(days=1)
    n_dup = int(0.015 * rows)
    B = pd.concat([B, B.sample(n_dup, random_state=seed + 1)])
    B = B.sample(frac=1, random_state=seed + 2).reset_index(drop=True)
    truth = {
        "unfixable (must abstain)": {"isolated amount typos": n_typo,
                                      "rows missing in target": n_missing,
                                      "extra rows in target": n_extra},
        "fixable (must repair)": {"currency=USD amounts": "x83",
                                   "currency=EUR amounts": "rounded to 0 decimals",
                                   "region=South dates": "+1 day",
                                   "exact duplicate rows": n_dup},
    }
    return A, B, oracle, truth


# ----------------------------------------------------------------------------
# Commands
# ----------------------------------------------------------------------------
def run_analysis(src, tgt, cols, cfg, out: Path) -> Investigation:
    print("Loading and cleaning data ...")
    A, B = prepare(src, cols, "source"), prepare(tgt, cols, "target")
    print("Investigating ...")
    inv = investigate(A, B, cfg)
    print_report(inv)
    write_outputs(inv, cols, out)
    return inv


def cmd_demo(args, cfg):
    A, B, _, truth = generate_demo(args.rows, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    A.to_csv(out / "demo_source.csv", index=False)
    B.to_csv(out / "demo_target.csv", index=False)
    print("Synthetic data generated with injected errors:")
    print(json.dumps(truth, indent=2))
    print(f"(CSV copies saved in {out}; you can re-run with the 'analyze' command)\n")
    run_analysis(A, B, DEMO_COLS, cfg, out)


def cmd_analyze(args, cfg):
    cols = {"key": args.key, "date": args.date, "amount": args.amount}
    src, tgt = pd.read_csv(args.source), pd.read_csv(args.target)
    run_analysis(src, tgt, cols, cfg, Path(args.out))


def cmd_benchmark(args, cfg):
    print(f"Benchmark: {args.runs} runs x {args.rows:,} rows (errors injected with known ground truth)\n")
    hdr = f"{'run':<4}{'repair prec':>12}{'repair recall':>14}{'issues':>14}{'oracle':>8}{'collateral':>11}{'recovered':>11}{'sec':>6}"
    print(hdr)
    print("-" * len(hdr))
    P, R, REC, COL = [], [], [], []
    for i in range(args.runs):
        A, B, oracle, _ = generate_demo(args.rows, 100 + i)
        a, b = prepare(A, DEMO_COLS, "source"), prepare(B, DEMO_COLS, "target")
        inv = investigate(a, b, cfg, verbose=False)
        applied = {(r.hypothesis, r.scope) for r in inv.repairs}
        tp = len(applied & EXPECTED_REPAIRS)
        prec = tp / len(applied) if applied else 0.0
        rec = tp / len(EXPECTED_REPAIRS)
        oracle_issues = evaluate(a, prepare(oracle, DEMO_COLS, "target"), cfg.tol)[0].issues
        denom = inv.initial.issues - oracle_issues
        recovered = (inv.initial.issues - inv.final.issues) / denom if denom else 1.0
        P.append(prec); R.append(rec); REC.append(recovered); COL.append(inv.collateral_total)
        print(f"{i + 1:<4}{prec:>12.0%}{rec:>14.0%}"
              f"{inv.initial.issues:>7,}->{inv.final.issues:<5,}{oracle_issues:>8,}"
              f"{inv.collateral_total:>11}{recovered:>11.1%}{inv.seconds:>6.1f}")
    print("-" * len(hdr))
    print(f"AVERAGE  repair precision={np.mean(P):.1%}  repair recall={np.mean(R):.1%}  "
          f"fixable-issues recovered={np.mean(REC):.1%}  collateral damage={sum(COL)} rows")
    print("(\"oracle\" = issues left after a perfect repair, i.e. the unfixable ones the engine must abstain on)")


def main():
    p = argparse.ArgumentParser(description="TraceProof AI - verified data reconciliation engine")
    sub = p.add_subparsers(dest="cmd")

    def common(sp):
        sp.add_argument("--min-support", type=int, default=15, help="min affected rows as evidence")
        sp.add_argument("--min-confidence", type=float, default=0.80)
        sp.add_argument("--tol", type=float, default=0.01, help="amount tolerance")

    d = sub.add_parser("demo", help="synthetic data + full investigation")
    d.add_argument("--rows", type=int, default=10000)
    d.add_argument("--seed", type=int, default=7)
    d.add_argument("--out", default="traceproof_out")
    common(d)
    a = sub.add_parser("analyze", help="compare two CSV files")
    a.add_argument("--source", required=True)
    a.add_argument("--target", required=True)
    a.add_argument("--key", required=True, help="record id column")
    a.add_argument("--date", required=True, help="date column")
    a.add_argument("--amount", required=True, help="numeric amount column")
    a.add_argument("--out", default="traceproof_out")
    common(a)
    b = sub.add_parser("benchmark", help="measure accuracy on injected errors")
    b.add_argument("--runs", type=int, default=5)
    b.add_argument("--rows", type=int, default=5000)
    common(b)

    args = p.parse_args()
    if args.cmd is None:
        args = p.parse_args(["demo"])
    cfg = Config(tol=args.tol, min_support=args.min_support, min_confidence=args.min_confidence)
    {"demo": cmd_demo, "analyze": cmd_analyze, "benchmark": cmd_benchmark}[args.cmd](args, cfg)


if __name__ == "__main__":
    main()
