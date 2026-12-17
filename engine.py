"""Explain unusual sanitized account windows and consolidate related observations."""
from collections import defaultdict
import numpy as np
from sklearn.metrics import average_precision_score, precision_score, recall_score

import app

TITLE = "Sentinel"
TAG = "Defensive analytics"
STAGES = ["Validate", "Score", "Explain", "Group"]
NAMES = ["Successes", "Failures", "Devices", "Regions"]
MEDIANS = np.array([12, 1, 1, 1])


def analyze(events, review_only=False):
    model, reference = app.baseline()
    features = np.array([values for _, _, values in events])
    scores = -model.score_samples(features)
    rank = np.searchsorted(reference, scores, side="right") / len(reference)
    flagged = scores > -model.offset_
    # Replace one feature at a time with a typical value and rescore the full batch.
    impacts = []
    for col, median in enumerate(MEDIANS):
        changed = features.copy()
        changed[:, col] = median
        impacts.append(scores + model.score_samples(changed))
    impacts = np.column_stack(impacts)
    cases = defaultdict(list)
    for i, (time, account, values) in enumerate(events):
        if review_only and not flagged[i]:
            continue
        reasons = [f"{NAMES[j]} {values[j]} (Δ {impacts[i,j]:.3f})"
                   for j in np.argsort(-impacts[i]) if impacts[i, j] > 0][:2]
        cases[account].append(dict(hour=time.isoformat() + "Z", rank=float(rank[i]),
                                   review=bool(flagged[i]), reasons=reasons))
    ordered = sorted(cases.items(), key=lambda c: -max(e["rank"] for e in c[1]))
    rows = []
    for account, windows in ordered:
        windows.sort(key=lambda x: x["hour"])
        peak = max(windows, key=lambda x: x["rank"])
        status = "Review" if any(w["review"] for w in windows) else "Baseline"
        rows.append([f"{account} · {status} · {len(windows)} windows",
                     peak["hour"] + " · " + (" / ".join(peak["reasons"]) or "No positive contribution"),
                     peak["rank"]])
    return dict(title="Account review queue", stats={"Windows": len(events), "Accounts": len(cases),
                "Flagged": int(flagged.sum()), "Grouped": sum(len(v) > 1 for v in cases.values())},
                summary="Rank is relative to synthetic activity. Δ measures the score drop when one count is replaced. Verify context with the account owner before acting.",
                rows=rows, timeline=dict(ordered))


def run(payload):
    return analyze(app.parse(payload.get("csv", app.SAMPLE.read_text())),
                   payload.get("view") == "review")


def benchmark():
    rng = np.random.default_rng(730)
    x = np.column_stack([rng.poisson(12, 2100), rng.poisson(1, 2100),
                         1 + rng.poisson(.6, 2100), 1 + rng.binomial(1, .12, 2100)])
    y = np.arange(len(x)) >= 2000
    x[y, 1] += rng.poisson(4, 100)
    x[y, 2] += rng.poisson(2, 100)
    model, _ = app.baseline()
    score = -model.score_samples(x)
    flags = score > -model.offset_
    return dict(title="Synthetic holdout", stats={"Windows": len(x), "Injected": int(y.sum()),
                "False alerts": int(flags[~y].sum()), "Missed": int((~flags[y]).sum())},
                summary="Independent simulated sample with 100 perturbed windows. These scores describe the generator only. Real alert quality requires analyst labels.",
                rows=[["Precision", "Fraction of flags with an injected change", precision_score(y, flags)],
                      ["Recall", "Fraction of injected changes flagged", recall_score(y, flags)],
                      ["Average precision", "Ranking across operating points", average_precision_score(y, score)]])


def scenarios():
    raw = app.SAMPLE.read_text().strip()
    repeated = raw + "\n2026-02-01T11:00Z,acct-03,5,18,6,3"
    output = {"Overview": run({}), "Flagged": run({"view": "review"}),
              "Repeated activity": run({"csv": repeated, "view": "review"}),
              "Evaluation": benchmark()}
    assert output["Flagged"]["stats"]["Flagged"] == 2
    assert len(output["Repeated activity"]["timeline"]["acct-03"]) == 2
    assert output["Evaluation"]["stats"]["Windows"] == 2100
    return output
