#!/usr/bin/env python3
"""Export line-numbered search strategy files as one flat CSV.

One row per search line across every database, so the strategy can be reviewed in a spreadsheet, pasted
into a PRISMA-S appendix table, or diffed after an amendment.

Columns: database, interface, date_run, line, query, results, line_note, strategy_note

`results` and `line_note` are filled from `<db>_counts.csv` if one sits beside the strategy file (written
by `scripts/run_pubmed_strategy.py`); otherwise they are left blank for whoever runs the search to
complete. `line_note` carries the database's own per-line warning (e.g. a phrase that matched nothing);
`strategy_note` carries the file-level `# note:` text and repeats on every row of that strategy, so the
two kinds of note are never conflated.

Usage:
    python3 scripts/export_search_csv.py --out protocol/search/search_strategies.csv \\
        protocol/search/strategy_*.txt
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_strategy import parse_all  # noqa: E402

CSV_FIELDS = ["database", "interface", "date_run", "line", "query",
              "results", "line_note", "strategy_note"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("strategies", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rows = []
    for strategy in parse_all(args.strategies):
        counts = strategy.counts()
        strategy_note = "; ".join(strategy.notes)
        for num, query in strategy.lines:
            count = counts.get(num, {})
            rows.append({
                "database": strategy.database,
                "interface": strategy.interface,
                "date_run": strategy.date_run,
                "line": num,
                "query": query,
                "results": count.get("results", ""),
                "line_note": count.get("note", ""),
                "strategy_note": strategy_note,
            })

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {args.out} — {len(rows)} search lines across {len(args.strategies)} databases")


if __name__ == "__main__":
    main()
