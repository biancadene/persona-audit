"""Label check: find cultural, national and ethnic labels in a persona schema.

Background: conditioning a language model on a cultural label (for example
"Collectivist (East Asian)") shifts its communication behaviour in
stereotyped ways, and adding situational context does not remove the
effect. The three situational variables of politeness theory (power
distance, social distance, size of imposition) reproduce the range of
communication behaviour without the stereotype.

  Williams (2026a) https://doi.org/10.5281/zenodo.21970217
  Williams (2026b) https://doi.org/10.5281/zenodo.22983112

This check reads a schema or a set of persona records and flags the fields
and values that carry such labels. It cannot see how a field is used, so
every flag is a prompt for review, not a verdict.
"""

import re

from .text import norm

# Field-name tokens that usually mark an identity label. Field names are
# split into words first, so "educational_background" or "trace_id" do not match.
IDENTITY_PREFIXES = ("cultur", "ethnic", "ethnie", "nationalit", "heritage",
                     "ancestr", "religio", "tribu", "tribe")
IDENTITY_WORDS = {"nation", "race", "racial", "origin", "origins", "origine", "caste"}
LANGUAGE_WORDS = {"language", "languages", "langue", "lang", "tongue", "dialect", "l1"}


def _tokens(name):
    name = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name))
    return [t for t in re.split(r"[^a-z0-9]+", norm(name)) if t]


def _is_identity_field(name):
    return any(t.startswith(IDENTITY_PREFIXES) or t in IDENTITY_WORDS for t in _tokens(name))


def _is_language_field(name):
    return any(t in LANGUAGE_WORDS for t in _tokens(name))

# Values that name broad cultural groupings or psychological orientations.
ORIENTATION = re.compile(r"collectivis|individualis|high.?context|low.?context")
BROAD_GROUP = re.compile(
    r"\bwestern|\beastern|east asian|south asian|southeast asian|middle eastern|"
    r"\basian\b|\bafrican\b|sub.?saharan|latin american|latino|latina|latinx|"
    r"hispanic|\beuropean\b|nordic|scandinavian|anglo|\barab\b|mediterranean|"
    r"caribbean|pacific islander|indigenous|native american|first nations|"
    r"occidental|oriental|asiatique|africain|europeen|maghrebin|antillais"
)
NATIONALITY = re.compile(
    r"\b(american|british|english|french|german|italian|spanish|portuguese|"
    r"dutch|irish|scottish|welsh|polish|russian|ukrainian|greek|turkish|"
    r"swedish|norwegian|danish|finnish|swiss|austrian|belgian|"
    r"chinese|japanese|korean|vietnamese|thai|filipino|indonesian|malaysian|"
    r"indian|pakistani|bangladeshi|sri lankan|nepali|"
    r"iranian|iraqi|syrian|lebanese|israeli|saudi|egyptian|moroccan|algerian|"
    r"tunisian|nigerian|ghanaian|kenyan|ethiopian|somali|south african|"
    r"senegalese|cameroonian|congolese|"
    r"mexican|brazilian|argentine|argentinian|colombian|peruvian|chilean|"
    r"venezuelan|cuban|haitian|jamaican|dominican|puerto rican|"
    r"canadian|australian|new zealander|"
    r"francais|allemand|italien|espagnol|chinois|japonais|marocain|algerien|"
    r"senegalais|haitien|bresilien|mexicain)\b"
)

SITUATIONAL = {
    "power_distance": ["low", "high"],
    "social_distance": ["close", "distant"],
    "imposition_size": ["small", "large"],
}

SUGGESTION = (
    "If this field shapes how the persona communicates (directness, deference, "
    "hedging, politeness), replace it with situational variables: "
    "power_distance (low/high), social_distance (close/distant), "
    "imposition_size (small/large). If it is needed only to describe who the "
    "persona is, keep it out of the text the model is prompted with."
)

LANGUAGE_SUGGESTION = ("Keep the language label out of behaviour-shaping prompt text "
                       "unless the task is about language itself.")

REASONS = {
    "identity": "field name suggests a cultural, ethnic or national identity label",
    "orientation": "values name a psychological orientation (e.g. collectivist/"
                   "individualist), which conflates a trait with a place",
    "broad_group": "values name broad cultural or regional groupings",
    "nationality": "values name nationalities",
    "language": "field holds a language label; native-language labels showed no "
                "consistent effect on task confidence in Williams (2026a), but check "
                "how it is rendered into prompts",
}


def _value_hits(values):
    hits = {"orientation": [], "broad_group": [], "nationality": []}
    for v in values:
        t = norm(v)
        if ORIENTATION.search(t):
            hits["orientation"].append(v)
        if BROAD_GROUP.search(t):
            hits["broad_group"].append(v)
        if NATIONALITY.search(t):
            hits["nationality"].append(v)
    return {k: sorted(set(v)) for k, v in hits.items() if v}


def check_fields(fields):
    """fields: dict of field name -> list of observed or permitted values.

    Returns a list of findings, most serious first. Each finding is a dict
    with field, severity ('flag' or 'review'), reasons, labelled values and
    a suggestion.
    """
    findings = []
    for name, values in fields.items():
        values = [str(v) for v in (values or []) if v is not None and str(v).strip()]
        reasons = []
        hits = _value_hits(values)
        if _is_language_field(name) and not _is_identity_field(name):
            # Language names ("English", "Spanish") are expected here.
            hits.pop("nationality", None)
        if _is_identity_field(name):
            reasons.append(REASONS["identity"])
        for kind in ("orientation", "broad_group", "nationality"):
            if kind in hits:
                reasons.append(REASONS[kind])
        language_only = not reasons and _is_language_field(name)
        if language_only:
            reasons.append(REASONS["language"])
        if not reasons:
            continue
        severity = "review" if language_only else "flag"
        labelled = sorted({v for vs in hits.values() for v in vs})
        findings.append({
            "field": name,
            "severity": severity,
            "reasons": reasons,
            "labelled_values": labelled[:20],
            "n_values": len(set(values)),
            "suggestion": SUGGESTION if severity == "flag" else LANGUAGE_SUGGESTION,
        })
    findings.sort(key=lambda f: (f["severity"] != "flag", f["field"]))
    return findings


def fields_from_schema(schema):
    """Accept the common schema shapes and return field -> values.

    Supported:
      {"field": ["a", "b"]}
      {"field": {"values": ["a", "b"]}}  (also "enum", "options", "allowed_values")
      {"dimensions": {...}} or {"properties": {...}} wrapping either of the above
      [{"name": "field", "values": [...]}, ...]
    """
    keys = ("values", "enum", "options", "allowed_values", "permitted_values", "levels")
    if isinstance(schema, dict):
        for wrapper in ("dimensions", "properties", "fields", "attributes"):
            if wrapper in schema and isinstance(schema[wrapper], (dict, list)):
                return fields_from_schema(schema[wrapper])
        out = {}
        for name, spec in schema.items():
            if isinstance(spec, list):
                out[name] = spec
            elif isinstance(spec, dict):
                vals = next((spec[k] for k in keys if k in spec), [])
                out[name] = vals if isinstance(vals, list) else list(vals)
            else:
                out[name] = [spec]
        return out
    if isinstance(schema, list):
        out = {}
        for item in schema:
            if isinstance(item, dict) and ("name" in item or "id" in item):
                name = item.get("name") or item.get("id")
                vals = next((item[k] for k in keys if k in item), [])
                out[name] = vals if isinstance(vals, list) else list(vals)
        return out
    raise ValueError("Unrecognised schema shape")


def fields_from_records(records, max_values=200):
    """Collect the distinct values of each field across persona records.
    Long free-text fields are skipped, since they are not labels."""
    out = {}
    for rec in records:
        for k, v in rec.items():
            if v is None:
                continue
            s = str(v)
            if len(s) > 80:
                out.setdefault(k, set())
                continue
            vals = out.setdefault(k, set())
            if len(vals) < max_values:
                vals.add(s)
    return {k: sorted(v) for k, v in out.items()}
