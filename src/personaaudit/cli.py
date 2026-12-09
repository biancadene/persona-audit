"""Command line: persona-audit labels ... | persona-audit coverage ..."""

import argparse
import csv
import json
import sys

from . import __version__
from .coverage import check_coverage, list_profiles, load_profile
from .io import read_hf, read_records, read_schema
from .labels import check_fields, fields_from_records, fields_from_schema


def _load(args, columns=None):
    if args.hf:
        return read_hf(args.hf, split=args.split, columns=columns, limit=args.limit)
    if not args.path:
        sys.exit("Give a file path, or --hf DATASET_NAME")
    return read_records(args.path, limit=args.limit)


def cmd_labels(args):
    if args.schema:
        fields = fields_from_schema(read_schema(args.schema))
    else:
        fields = fields_from_records(_load(args))
    findings = check_fields(fields)
    if args.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
        return 1 if any(f["severity"] == "flag" for f in findings) else 0
    if not findings:
        print(f"No cultural, national or ethnic labels found in {len(fields)} fields.")
        return 0
    print(f"Checked {len(fields)} fields. {len(findings)} to look at:\n")
    for f in findings:
        print(f"[{f['severity'].upper()}] {f['field']}")
        for r in f["reasons"]:
            print(f"  - {r}")
        if f["labelled_values"]:
            shown = ", ".join(f["labelled_values"][:8])
            more = "" if len(f["labelled_values"]) <= 8 else ", ..."
            print(f"  values: {shown}{more}")
        print(f"  suggestion: {f['suggestion']}\n")
    return 1 if any(f["severity"] == "flag" for f in findings) else 0


def cmd_coverage(args):
    if args.list_profiles:
        print("\n".join(list_profiles()))
        return 0
    if not args.profile:
        sys.exit("Give --profile (a built-in name or a .json file). "
                 "See --list-profiles.")
    profile = load_profile(args.profile)
    cols = args.text + ([args.region_col] if args.region_col else [])
    records = _load(args, columns=cols)
    if args.region_col:
        records = [r for r in records if str(r.get(args.region_col, "")) == args.region]
        if not records:
            sys.exit(f"No personas with {args.region_col} == {args.region!r}")
    missing = [c for c in args.text if records and c not in records[0]]
    if missing:
        sys.exit(f"Text column(s) not found: {', '.join(missing)}. "
                 f"Columns: {', '.join(records[0].keys())}")
    texts = [" ".join(str(r.get(c) or "") for c in args.text) for r in records]
    summary, matches = check_coverage(texts, profile)

    if args.matches:
        with open(args.matches, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["community", "persona_index", "background_only", "matching_sentences",
                        "hand_code", "notes", "text"])
            for m in matches:
                w.writerow([m["community"], m["persona_index"], m["background_only"],
                            " | ".join(m["sentences"]), "", "", m["text"]])
    if args.json:
        print(json.dumps({"region": profile.get("region"), "personas": len(texts),
                          "summary": summary}, ensure_ascii=False, indent=2))
        return 0

    print(f"{profile.get('region', args.profile)}: {len(texts):,} personas\n")
    width = max(len(r["community"]) for r in summary)
    print(f"{'community'.ljust(width)}  {'status':15}  mentions  in present")
    for r in summary:
        print(f"{r['community'].ljust(width)}  {r['status']:15}  "
              f"{r['personas_mentioning']:>8}  {r['mentioning_in_present']:>10}")
    absent = [r["community"] for r in summary if r["status"] == "absent"]
    past = [r["community"] for r in summary if r["status"] == "background only"]
    print()
    if absent:
        print(f"Never mentioned: {', '.join(absent)}")
    if past:
        print("Mentioned only as background (ancestors, parents, history, travel), "
              f"never as who a persona is: {', '.join(past)}")
    print("\nA mention is not membership. Read the matches before reporting results"
          + (f" (saved to {args.matches})." if args.matches else " (use --matches FILE.csv)."))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="persona-audit",
                                description="Check persona datasets for cultural labels "
                                            "and missing communities.")
    p.add_argument("--version", action="version", version=f"persona-audit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def source(sp):
        sp.add_argument("path", nargs="?", help="persona file (.csv, .json, .jsonl)")
        sp.add_argument("--hf", help="Hugging Face dataset name instead of a file")
        sp.add_argument("--split", default="train")
        sp.add_argument("--limit", type=int, help="read only the first N personas")
        sp.add_argument("--json", action="store_true", help="print JSON instead of text")

    lab = sub.add_parser("labels", help="flag cultural, national and ethnic labels")
    source(lab)
    lab.add_argument("--schema", help="persona schema (.json) instead of persona records")
    lab.set_defaults(func=cmd_labels)

    cov = sub.add_parser("coverage", help="find communities a region's personas leave out")
    source(cov)
    cov.add_argument("--profile", help="built-in profile name or a profile .json file")
    cov.add_argument("--list-profiles", action="store_true")
    cov.add_argument("--text", nargs="+", default=["cultural_background"],
                     help="text column(s) to search (default: cultural_background)")
    cov.add_argument("--region-col", help="column holding the region, to filter on")
    cov.add_argument("--region", help="value of --region-col to keep")
    cov.add_argument("--matches", help="save every match to this CSV for hand-coding")
    cov.set_defaults(func=cmd_coverage)

    args = p.parse_args(argv)
    if getattr(args, "region_col", None) and not args.region:
        p.error("--region-col needs --region")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
