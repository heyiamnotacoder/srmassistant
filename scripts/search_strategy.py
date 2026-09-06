#!/usr/bin/env python3
"""Canonical reader for line-numbered search strategy files.

One parser, shared by run_pubmed_strategy.py, export_search_csv.py and
make_search_docx.py, so a strategy file can never parse differently depending
on which script reads it.

File format (`protocol/search/strategy_<db>.txt`):

    # database: PubMed (MEDLINE)     <- metadata: '#' then 'key: value'
    # note: free text                <- repeatable; collected in .notes
    // ignored                       <- comment
    1|"Dermatitis, Atopic"[Mesh]     <- search line: 'N|query'
    3|#1 OR #2                       <- '#N' inside a query is a line reference

A line beginning with '#' is always metadata — search lines begin with their
number, so '#' is never ambiguous at the start of a line. '#N' references
inside a query are untouched.

Recognised metadata keys: database, interface, date_run, final_line,
final_results. 'note' is repeatable and collected separately.

Standard library only.
"""

import csv
import pathlib
import sys

METADATA_KEYS = ("database", "interface", "date_run", "final_line", "final_results")


class Strategy:
    """One parsed strategy file."""

    def __init__(self, path, meta, notes, lines):
        self.path = pathlib.Path(path)
        self.meta = meta
        self.notes = notes
        self.lines = lines  # [(int line_number, str query)], file order

    @property
    def database(self):
        """Human name of the database, falling back to the filename stem."""
        return self.meta.get("database") or self.path.stem.replace("strategy_", "")

    @property
    def slug(self):
        """Short key used in sibling filenames: strategy_pubmed.txt -> 'pubmed'."""
        return self.path.stem.replace("strategy_", "")

    @property
    def interface(self):
        return self.meta.get("interface", "")

    @property
    def date_run(self):
        return self.meta.get("date_run", "")

    @property
    def numbers(self):
        return [num for num, _ in self.lines]

    def query(self, num):
        return dict(self.lines)[num]

    def validate_numbering(self):
        """Return a list of problems: lines must be 1..N, ascending, no gaps."""
        nums = self.numbers
        problems = []
        if not nums:
            problems.append(f"{self.path}: no search lines found")
            return problems
        if nums != sorted(nums):
            problems.append(f"{self.path}: lines are not in ascending order: {nums}")
        expected = list(range(1, len(nums) + 1))
        if sorted(nums) != expected:
            missing = sorted(set(expected) - set(nums))
            dupes = sorted({n for n in nums if nums.count(n) > 1})
            if missing:
                problems.append(f"{self.path}: lines must run 1..{len(nums)} with no gaps; missing {missing}")
            if dupes:
                problems.append(f"{self.path}: duplicate line number(s) {dupes}")
        return problems

    def counts(self):
        """Per-line results from the sibling <slug>_counts.csv, or {} if absent.

        Returns {int line: {'results': str, 'note': str}} — the runner's
        per-line warnings, kept distinct from the file-level '# note:' text.
        """
        candidate = self.path.parent / f"{self.slug}_counts.csv"
        if not candidate.exists():
            return {}
        out = {}
        with candidate.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                try:
                    out[int(row["line"])] = {
                        "results": row.get("results", ""),
                        "note": row.get("note", ""),
                    }
                except (ValueError, KeyError):
                    continue
        return out


def parse(path):
    """Parse one strategy file into a Strategy. Exits on a malformed search line."""
    meta, notes, lines = {}, [], []
    for lineno, raw in enumerate(
        pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1
    ):
        text = raw.strip()
        if not text or text.startswith("//"):
            continue
        if text.startswith("#"):
            key, sep, value = text.lstrip("# ").partition(":")
            if not sep:
                continue
            key, value = key.strip().lower(), value.strip()
            if key == "note":
                notes.append(value)
            else:
                meta.setdefault(key, value)
            continue
        num, sep, query = text.partition("|")
        if not sep or not num.strip().isdigit():
            sys.exit(f"{path}:{lineno}: malformed line (expected 'N|query'): {raw[:80]!r}")
        lines.append((int(num.strip()), query.strip()))
    return Strategy(path, meta, notes, lines)


def parse_all(paths):
    """Parse several strategy files, exiting if any has invalid line numbering."""
    strategies = [parse(p) for p in paths]
    problems = [p for s in strategies for p in s.validate_numbering()]
    if problems:
        sys.exit("ERROR: invalid strategy numbering:\n  " + "\n  ".join(problems))
    return strategies
