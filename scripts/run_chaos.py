from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_lab.chaos import load_queries, run_cache_comparison, run_simulation
from reliability_lab.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--out", default="reports/metrics.json")
    parser.add_argument("--comparison-out", default="reports/cache_comparison.json")
    args = parser.parse_args()
    config = load_config(args.config)
    queries = load_queries()
    metrics = run_simulation(config, queries)
    metrics.write_json(args.out)
    comparison = run_cache_comparison(config, queries)
    Path(args.comparison_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.comparison_out).write_text(json.dumps(comparison, indent=2))
    print(f"wrote {args.out}")
    print(f"wrote {args.comparison_out}")


if __name__ == "__main__":
    main()
