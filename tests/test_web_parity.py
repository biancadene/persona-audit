"""The web page's JavaScript engine must give the same answers as the package."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from personaaudit import check_coverage, check_fields, fields_from_records, fields_from_schema, load_profile
from personaaudit.io import read_records, read_schema

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
from build import config  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

FIELD_CASES = {
    "cultural_background": ["Collectivist (East Asian)", "Individualist (Western)", "Nordic"],
    "primary_language": ["English", "Spanish", "Fulfulde"],
    "persona_type": ["Japanese engineer", "manager"],
    "countryOfOrigin": ["x"], "trace_id": ["a"], "educational_background": ["university"],
    "Ethnicity": ["y"], "native_lang": ["Français"],
}


def run_node(payload):
    script = """
const {makeEngine} = require(process.argv[1]);
const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const E = makeEngine(inp.config);
const out = {
  schema: E.checkFields(E.fieldsFromSchema(inp.schema)),
  cases: E.checkFields(inp.cases),
  records: E.checkFields(E.fieldsFromRecords(inp.records)),
  coverage: E.checkCoverage(inp.texts, inp.config.profiles.guyane),
  csv: E.parseCSV(inp.csv),
};
process.stdout.write(JSON.stringify(out));
"""
    res = subprocess.run(["node", "-e", script, str(ROOT / "web" / "engine.js")],
                         input=json.dumps(payload), capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def test_web_engine_matches_package():
    schema = read_schema(ROOT / "examples" / "schema.json")
    records = read_records(ROOT / "examples" / "personas_guyane.csv")
    texts = [r["cultural_background"] for r in records] + [
        "Ses grands-parents venus de la Dominique.", "Elle visite la Dominique.",
        "Chinois de Cayenne, il tient un libre-service.", "Né à Georgetown (Guyana)."]
    csv_text = (ROOT / "examples" / "personas_guyane.csv").read_text(encoding="utf-8")
    js = run_node({"config": config(), "schema": schema, "cases": FIELD_CASES,
                   "records": records, "texts": texts, "csv": csv_text})

    assert js["schema"] == check_fields(fields_from_schema(schema))
    assert js["cases"] == check_fields(FIELD_CASES)
    assert js["records"] == check_fields(fields_from_records(records))
    py_sum, py_matches = check_coverage(texts, load_profile("guyane"))
    js_sum = js["coverage"]["summary"]
    for a, b in zip(js_sum, py_sum):
        assert a["community"] == b["community"] and a["status"] == b["status"]
        assert a["personas_mentioning"] == b["personas_mentioning"]
        assert a["mentioning_in_present"] == b["mentioning_in_present"]
        assert abs(a["share_mentioning_pct"] - b["share_mentioning_pct"]) < 0.011
    assert len(js_sum) == len(py_sum)
    assert [(m["community"], m["persona_index"], m["background_only"]) for m in js["coverage"]["matches"]] == \
           [(m["community"], m["persona_index"], m["background_only"]) for m in py_matches]
    assert js["csv"] == records
