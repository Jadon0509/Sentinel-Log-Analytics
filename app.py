"""Defensive triage of sanitized hourly authentication summaries."""
import csv
import io
from pathlib import Path
from datetime import datetime
from functools import lru_cache
import numpy as np
from sklearn.ensemble import IsolationForest

PORT = 8102
SAMPLE = Path(__file__).with_name("sample.csv")
FIELDS = ["hour", "account", "success", "failure", "devices", "regions"]


def parse(raw):
    if not isinstance(raw, str):
        raise ValueError("Expected CSV text")
    try:
        reader = csv.DictReader(io.StringIO(raw.strip()), strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected header")
        seen = set()
        events = []
        for row in reader:
            if len(events) >= 2000 or None in row or None in row.values():
                raise ValueError("Invalid row count or width")
            stamp = datetime.strptime(row["hour"], "%Y-%m-%dT%H:00Z")
            user = row["account"].strip()
            key = (stamp, user)
            values = [int(row[n]) for n in FIELDS[2:]]
            if not user or len(user) > 60 or key in seen or not all(0 <= v <= 100000 for v in values):
                raise ValueError("Invalid aggregate")
            seen.add(key)
            events.append((stamp, user, values))
    except csv.Error as exc:
        raise ValueError("Malformed CSV") from exc
    if not events:
        raise ValueError("Empty input")
    return events


@lru_cache(maxsize=1)
def baseline():
    rng = np.random.default_rng(42)
    reference = np.column_stack([rng.poisson(12, 1200), rng.poisson(1, 1200),
                                 1+rng.poisson(.6, 1200), 1+rng.binomial(1, .12, 1200)])
    model = IsolationForest(n_estimators=128, random_state=42, contamination=.03).fit(reference)
    return model, np.sort(-model.score_samples(reference))


def run(data):
    events = parse(data.get("csv") or SAMPLE.read_text())
    model, ref = baseline()
    features = np.array([e[2] for e in events])
    scores = -model.score_samples(features)
    ranks = np.searchsorted(ref, scores, side="right") / len(ref)
    flags = model.predict(features) == -1
    rows = []
    for i in np.argsort(-scores, kind="stable"):
        stamp, account, (ok, fail, devices, regions) = events[i]
        if data.get("view") == "review" and not flags[i]:
            continue
        label = "Review" if flags[i] else "Baseline"
        rows.append([f"{label} · {account} · {ranks[i]:.1%} percentile",
                     f"{stamp:%d %b %Y · %H:00} UTC\n{ok} successful · {fail} failed · {devices} devices · {regions} regions",
                     float(ranks[i])])
    return dict(title="Authentication review", rows=rows,
                stats={"Windows":len(events), "Accounts":len({e[1] for e in events}),
                       "Review":int(flags.sum()), "Failures":int(features[:,1].sum())},
                summary="Bars show anomaly rank against a synthetic reference, not breach probability. Review unusual windows with the account owner and compare them with approved changes.")


if __name__ == "__main__":
    import sys
    import json
    print(json.dumps(run({"csv":Path(sys.argv[1]).read_text() if len(sys.argv)>1 else ""}), indent=2))
