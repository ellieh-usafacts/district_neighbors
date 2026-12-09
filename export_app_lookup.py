"""Export the peer set as a compact JSON lookup for the ChatGPT app POC.

Reads output/district_peers.parquet, output/district_features.parquet and
output/peer_set_version.json (run build_peers.ipynb first) and writes
output/app_lookup/tx_similar_districts.json: the top TOP peers per district,
keyed by the TEA 6-digit district number as a zero-padded string.

Usage: .venv/bin/python export_app_lookup.py [--top 10]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

OUT = Path("output")


def build(top: int) -> dict:
    peers = pd.read_parquet(OUT / "district_peers.parquet")
    feat = pd.read_parquet(OUT / "district_features.parquet")
    version = json.loads((OUT / "peer_set_version.json").read_text())

    for col in ("district_number", "peer_district_number"):
        assert peers[col].str.fullmatch(r"\d{6}").all(), col
    assert feat["district_number"].is_unique

    peers = peers[peers["peer_rank"] <= top].sort_values(["district_number", "peer_rank"])
    info = feat.set_index("district_number")

    districts = {}
    for district, rows in peers.groupby("district_number", sort=True):
        districts[district] = {
            "name": info.at[district, "district_name"],
            "few_close_peers": bool(info.at[district, "few_close_peers"]),
            "peers": [
                {
                    "district": r.peer_district_number,
                    "name": r.peer_district_name,
                    "rank": int(r.peer_rank),
                    "distance": round(float(r.distance), 3),
                    "match_reasons": [s.strip() for s in r.match_reasons.split(",")],
                }
                for r in rows.itertuples()
            ],
        }
    assert len(districts) == len(feat)
    assert all(len(d["peers"]) == top for d in districts.values())

    return {
        "peer_set": {
            "state": version["state"],
            "build_date": version["build_date"],
            "method": "k-nearest neighbors, equal weights, Euclidean distance on z-scores",
            "features": [version["match_reasons"]["labels"][f] for f in version["features"]],
            "peers_per_district": top,
            "years": version["years"],
            "universe": version["universe_rules"],
        },
        "districts": districts,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    lookup = build(args.top)
    path = OUT / "app_lookup" / "tx_similar_districts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(lookup, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"wrote {path} ({path.stat().st_size / 1024:.0f} KB, {len(lookup['districts'])} districts)")


if __name__ == "__main__":
    main()
