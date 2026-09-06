#!/usr/bin/env python3
"""Run a line-numbered PubMed search strategy against NCBI E-utilities and record hit counts.

Strategy file format is documented in scripts/search_strategy.py — `N|query` per
search line, `# key: value` metadata, `//` comments.

`#N` references are resolved on NCBI's history server (`usehistory=y` + `WebEnv`), the same way a database
search interface holds numbered result sets. Lines must be numbered from 1 and are executed in order.
Expanding references textually instead produces multi-kilobyte URLs that E-utilities rejects with a 502.

Usage:
    python3 scripts/run_pubmed_strategy.py protocol/search/strategy_pubmed.txt --email you@example.org
    python3 scripts/run_pubmed_strategy.py <file> --email you@example.org \\
        --csv protocol/search/pubmed_counts.csv

NCBI's E-utilities usage policy requires every request to identify the caller by
`tool` and `email`; supply --email (or set the NCBI_EMAIL environment variable).

The CSV records database and date_run alongside each line, so the four things
PRISMA-S requires to reproduce a search — query, database, date, yield — are all
machine-recorded rather than left to hand-typed metadata.

Standard library only. Respects NCBI's 3-requests-per-second guidance.
"""
import argparse
import csv
import datetime
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_strategy import parse  # noqa: E402

ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
REF = re.compile(r"#(\d+)")
TOOL = "srmassistant"
CSV_FIELDS = ["database", "date_run", "line", "query", "results", "note"]


def fetch(params, retries, timeout):
    """POST to E-utilities and return the parsed JSON, retrying transient failures.

    Returns (payload, error_message). A non-None error means every attempt failed.
    """
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                ESEARCH,
                data=urllib.parse.urlencode(params).encode(),
                headers={"User-Agent": f"{TOOL}/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp), None
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            # 4xx other than 429 will not fix themselves on retry.
            if exc.code < 500 and exc.code != 429:
                return None, last
        except urllib.error.URLError as exc:
            last = f"network error: {exc.reason}"
        except socket.timeout:
            last = f"timed out after {timeout}s"
        except json.JSONDecodeError as exc:
            last = f"unparseable response from E-utilities: {exc}"
        if attempt < retries - 1:
            time.sleep(2 ** attempt)
    return None, f"{last} (after {retries} attempts)"


def run(strategy, email, delay=0.4, retries=3, timeout=90, on_row=None):
    """Execute lines in order on the history server, resolving #N against prior query keys.

    Calls on_row(row) as each line completes, so counts already fetched survive a
    later failure. Returns (rows, error_message).
    """
    webenv = None
    keys = {}
    rows = []
    queries = dict(strategy.lines)
    date_run = datetime.date.today().isoformat()

    for num in strategy.numbers:
        try:
            query = REF.sub(lambda m: "#" + str(keys[int(m.group(1))]), queries[num])
        except KeyError as exc:
            return rows, f"line #{num} references #{exc.args[0]}, which has not been run yet"

        params = {
            "db": "pubmed", "term": query, "retmode": "json", "retmax": "0",
            "usehistory": "y", "tool": TOOL, "email": email,
        }
        if webenv:
            params["WebEnv"] = webenv

        payload, error = fetch(params, retries, timeout)
        time.sleep(delay)
        if error:
            return rows, f"line #{num}: {error}"

        result = payload.get("esearchresult", {})
        if "ERROR" in result:
            return rows, f"line #{num}: {result['ERROR']}"
        if "querykey" not in result:
            return rows, f"line #{num}: E-utilities returned no querykey (got keys: {sorted(result)})"

        webenv = result.get("webenv", webenv)
        keys[num] = int(result["querykey"])
        warn = result.get("warninglist", {}).get("outputmessages")
        row = {
            "database": strategy.database,
            "date_run": date_run,
            "line": num,
            "query": queries[num],
            "results": int(result.get("count", 0)),
            "note": warn[0] if warn else "",
        }
        rows.append(row)
        if on_row:
            on_row(row)
    return rows, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("strategy", help="line-numbered strategy file")
    ap.add_argument("--csv", help="write results to this CSV as well as stdout")
    ap.add_argument("--email", default=os.environ.get("NCBI_EMAIL"),
                    help="contact email required by NCBI's E-utilities usage policy "
                         "(or set NCBI_EMAIL)")
    args = ap.parse_args()

    if not args.email:
        sys.exit(
            "ERROR: NCBI's E-utilities policy requires a contact email on every request.\n"
            "Pass --email you@example.org, or set NCBI_EMAIL."
        )

    strategy = parse(args.strategy)
    problems = strategy.validate_numbering()
    if problems:
        sys.exit("ERROR: " + "\n  ".join(problems))

    # Stream rows to the CSV as they arrive so a mid-strategy failure keeps the
    # counts already paid for in rate-limited requests.
    handle = writer = None
    if args.csv:
        handle = open(args.csv, "w", newline="", encoding="utf-8")
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()

    def on_row(row):
        print(f"#{row['line']:<3} {row['results']:>9,}  {row['query'][:88]}")
        if row["note"]:
            print(f"       note: {row['note']}")
        if writer:
            writer.writerow(row)
            handle.flush()

    try:
        rows, error = run(strategy, args.email, on_row=on_row)
    finally:
        if handle:
            handle.close()

    if args.csv and rows:
        print(f"\nWrote {args.csv} ({len(rows)} line(s))")

    if error:
        sys.exit(f"\nERROR: {error}\n{len(rows)} line(s) completed and kept.")


if __name__ == "__main__":
    main()
