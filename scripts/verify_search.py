#!/usr/bin/env python3
"""Cross-check the search deliverables against each other.

PRISMA-S requires a search to be reproducible from what is written down: the exact
query, the database, the date it was run, and the number of hits. Those four facts
currently live in three places that can drift apart —

  protocol/search/strategy_<db>.txt   `# date_run:`, `# final_line:`, `# final_results:`
  protocol/search/<db>_counts.csv     per-line yields written by run_pubmed_strategy.py
  protocol/search/search_log.md       the human-facing table

— so this script reports every disagreement between them and exits nonzero if any
strategy is internally inconsistent. It writes nothing: search_log.md is
hand-maintained prose, and a generator would flatten the reasoning it carries.

Usage:
    python3 scripts/verify_search.py
    python3 scripts/verify_search.py --search-dir protocol/search

Standard library only.
"""
import argparse
import os
import pathlib
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_strategy import parse  # noqa: E402

PENDING = {"", "-", "—", "pending", "not run", "tbd", "n/a"}
ROW = re.compile(r"^\|(?!\s*-)(.+)\|\s*$")


def is_pending(value):
    return str(value).strip().lower().lstrip("*").rstrip("*") in PENDING


def as_int(value):
    """Parse '2,515' or '**2,515**' as 2515; return None if it isn't a number."""
    cleaned = str(value).strip().strip("*").replace(",", "")
    return int(cleaned) if cleaned.isdigit() else None


def log_rows(path):
    """Yield {database, interface, date_run, final_line, results} from the log's first table."""
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line.strip())
        if not m:
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        if len(cells) < 5 or cells[0].lower() == "database":
            continue
        rows.append({
            "database": cells[0], "interface": cells[1], "date_run": cells[2],
            "final_line": cells[3], "results": cells[4],
        })
    return rows


def check(search_dir):
    problems, notes = [], []
    strategies = [parse(p) for p in sorted(search_dir.glob("strategy_*.txt"))]
    if not strategies:
        return [f"no strategy_*.txt files in {search_dir}"], []

    log = {r["database"].lower(): r for r in log_rows(search_dir / "search_log.md")}

    for s in strategies:
        problems.extend(s.validate_numbering())
        counts = s.counts()
        declared_line = s.meta.get("final_line", "")
        declared_results = s.meta.get("final_results", "")
        last_line = s.numbers[-1] if s.numbers else None

        # final_line must name a line that exists, and normally the last one.
        if declared_line and not is_pending(declared_line):
            if as_int(declared_line) not in s.numbers:
                problems.append(
                    f"{s.path.name}: '# final_line: {declared_line}' is not one of the "
                    f"file's search lines (1..{last_line})")
            elif as_int(declared_line) != last_line:
                notes.append(
                    f"{s.path.name}: final_line is {declared_line} but the file ends at "
                    f"line {last_line}")

        # final_results must match the counts CSV for that line.
        if counts:
            target = as_int(declared_line) or last_line
            recorded = as_int(counts.get(target, {}).get("results"))
            declared = as_int(declared_results)
            if recorded is not None and declared is not None and recorded != declared:
                problems.append(
                    f"{s.path.name}: '# final_results: {declared_results}' disagrees with "
                    f"{s.slug}_counts.csv line {target} ({recorded:,})")
            elif recorded is not None and declared is None and not is_pending(declared_results):
                problems.append(
                    f"{s.path.name}: '# final_results: {declared_results}' is not a number, "
                    f"but {s.slug}_counts.csv records {recorded:,}")
        elif not is_pending(declared_results):
            notes.append(
                f"{s.path.name}: reports {declared_results} records but has no "
                f"{s.slug}_counts.csv — per-line yields are unrecorded")

        # A run strategy must say when it was run.
        if not is_pending(declared_results) and is_pending(s.date_run):
            problems.append(
                f"{s.path.name}: has results but no '# date_run:' — PRISMA-S requires the "
                f"date each database was searched")

        # The log table must agree with the strategy header.
        row = log.get(s.database.lower())
        if row is None:
            notes.append(f"search_log.md: no row for '{s.database}'")
        else:
            for field, declared_value in (("date_run", s.date_run),
                                          ("final_line", declared_line),
                                          ("results", declared_results)):
                logged = row[field]
                if is_pending(logged) and is_pending(declared_value):
                    continue
                if as_int(logged) is not None and as_int(declared_value) is not None:
                    if as_int(logged) != as_int(declared_value):
                        problems.append(
                            f"search_log.md '{s.database}' {field}={logged} disagrees with "
                            f"{s.path.name} ({declared_value})")
                elif logged.strip("* ") != str(declared_value).strip() and not (
                        is_pending(logged) or is_pending(declared_value)):
                    notes.append(
                        f"search_log.md '{s.database}' {field}={logged!r} differs from "
                        f"{s.path.name} ({declared_value!r})")

    return problems, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--search-dir", default="protocol/search")
    args = ap.parse_args()

    search_dir = pathlib.Path(args.search_dir)
    if not search_dir.exists():
        sys.exit(f"ERROR: {search_dir} not found")

    problems, notes = check(search_dir)

    for n in notes:
        print(f"note: {n}")
    if problems:
        print("\nERROR: the search deliverables disagree:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)
    print(f"\nOK: search deliverables in {search_dir} are internally consistent"
          f"{f' ({len(notes)} note(s) above)' if notes else ''}")


if __name__ == "__main__":
    main()
