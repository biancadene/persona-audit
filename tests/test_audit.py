from pathlib import Path

from personaaudit import (check_coverage, check_fields, fields_from_records,
                          fields_from_schema, list_profiles, load_profile)
from personaaudit.cli import main
from personaaudit.io import read_records, read_schema

EX = Path(__file__).resolve().parent.parent / "examples"


def by_field(findings):
    return {f["field"]: f for f in findings}


def test_schema_flags_cultural_background_not_education():
    fields = fields_from_schema(read_schema(EX / "schema.json"))
    found = by_field(check_fields(fields))
    assert found["cultural_background"]["severity"] == "flag"
    assert any("orientation" in r for r in found["cultural_background"]["reasons"])
    assert found["primary_language"]["severity"] == "review"
    assert "educational_background" not in found
    assert "seniority" not in found


def test_field_name_tokens_avoid_false_positives():
    found = by_field(check_fields({"trace_id": ["a"], "original_text": ["b"],
                                   "countryOfOrigin": ["x"], "Ethnicity": ["y"]}))
    assert "trace_id" not in found and "original_text" not in found
    assert "countryOfOrigin" in found and "Ethnicity" in found


def test_nationality_values_flagged_in_neutral_field():
    found = by_field(check_fields({"persona_type": ["Japanese engineer", "manager"]}))
    assert found["persona_type"]["labelled_values"] == ["Japanese engineer"]


def test_schema_shapes():
    assert fields_from_schema({"a": ["x"]}) == {"a": ["x"]}
    assert fields_from_schema({"properties": {"a": {"enum": ["x"]}}}) == {"a": ["x"]}
    assert fields_from_schema([{"name": "a", "values": ["x"]}]) == {"a": ["x"]}


def test_records_skip_long_text():
    recs = [{"bio": "x" * 200, "nationality": "French"}]
    fields = fields_from_records(recs)
    assert fields["bio"] == [] and fields["nationality"] == ["French"]


def test_profiles_load():
    assert {"guyane", "guadeloupe", "martinique", "reunion"} <= set(list_profiles())
    assert "Chinese" in load_profile("guyane")["communities"]


def test_coverage_statuses():
    recs = read_records(EX / "personas_guyane.csv")
    texts = [r["cultural_background"] for r in recs]
    summary, matches = check_coverage(texts, load_profile("guyane"))
    status = {r["community"]: r["status"] for r in summary}
    assert status["Chinese"] == "background only"
    assert status["Haitian"] == "present"
    assert status["Kali'na"] == "present"
    assert status["Lebanese / Syrian"] == "absent"
    assert status["Javanese"] == "absent"
    assert any(m["community"] == "Chinese" and m["background_only"] for m in matches)


def test_cli_runs(tmp_path, capsys):
    assert main(["labels", "--schema", str(EX / "schema.json")]) == 1
    out = tmp_path / "m.csv"
    assert main(["coverage", str(EX / "personas_guyane.csv"), "--profile", "guyane",
                 "--region-col", "departement", "--region", "Guyane",
                 "--matches", str(out)]) == 0
    assert out.exists()
    text = capsys.readouterr().out
    assert "Never mentioned" in text and "Lebanese" in text
