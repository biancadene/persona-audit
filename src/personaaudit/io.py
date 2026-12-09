"""Reading persona files: CSV, JSON, JSONL, or a Hugging Face dataset."""

import csv
import json
from pathlib import Path


def read_records(path, limit=None):
    """Return a list of dicts from a .csv, .json or .jsonl file."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    elif suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    elif suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else data.get("personas") or data.get("data")
        if not isinstance(rows, list):
            raise ValueError("A .json persona file must be a list of records, "
                             "or hold one under 'personas' or 'data'")
    else:
        raise ValueError(f"Unsupported file type: {suffix} (use .csv, .json or .jsonl)")
    return rows[:limit] if limit else rows


def read_hf(name, split="train", columns=None, limit=None):
    """Load a Hugging Face dataset as a list of dicts. Needs `datasets`."""
    try:
        from datasets import load_dataset
    except ImportError as e:
        raise SystemExit("Reading from Hugging Face needs the extra: "
                         "pip install 'persona-audit[hf]'") from e
    ds = load_dataset(name, split=split)
    if columns:
        ds = ds.select_columns([c for c in columns if c in ds.column_names])
    if limit:
        ds = ds.select(range(min(limit, len(ds))))
    return ds.to_list()


def read_schema(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
