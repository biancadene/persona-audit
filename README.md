# persona-audit

Check AI persona datasets for two problems that published audits have found in real systems:

1. **Cultural labels that shape behaviour.** Persona schemas often carry fields like `cultural_background: "Collectivist (East Asian)"`. When that label is rendered into a prompt, language models shift their communication in stereotyped ways, and adding situational context does not undo it.
2. **Communities written out.** Synthetic persona sets built from census categories can leave out communities that have lived in a place for generations, or mention them only as someone's grandparents.

`persona-audit` runs both checks on a schema or a persona file and tells you what to look at. It makes no API calls and has no required dependencies.

## Install

```
pip install git+https://github.com/biancadene/persona-audit
```

To read datasets straight from Hugging Face:

```
pip install "persona-audit[hf] @ git+https://github.com/biancadene/persona-audit"
```

## Check 1: labels

```
persona-audit labels --schema examples/schema.json
```

```
[FLAG] cultural_background
  - field name suggests a cultural, ethnic or national identity label
  - values name a psychological orientation (e.g. collectivist/individualist), which conflates a trait with a place
  - values name broad cultural or regional groupings
  values: Collectivist (East Asian), Individualist (Western), Latin American, ...
  suggestion: If this field shapes how the persona communicates (directness, deference,
  hedging, politeness), replace it with situational variables: power_distance (low/high),
  social_distance (close/distant), imposition_size (small/large). If it is needed only to
  describe who the persona is, keep it out of the text the model is prompted with.

[REVIEW] primary_language
```

You can also point it at persona records (`.csv`, `.json`, `.jsonl`) instead of a schema, and it will read the distinct values of each field. The command exits with code 1 when anything is flagged, so it can run in CI.

**Why situational variables.** In politeness theory, directness, deference and hedging depend on three things in a given interaction: how much power separates the speakers, how well they know each other, and how big the request is. A persona system can set those directly. In controlled tests, those three variables reproduced the full range of politeness behaviour that cultural labels produced, without the stereotypes about competence that came with the labels ([Williams, 2026b](https://doi.org/10.5281/zenodo.22983112)).

## Check 2: coverage

```
persona-audit coverage personas.csv --profile guyane \
    --region-col departement --region Guyane --matches matches.csv
```

```
community                           status           mentions  in present
Javanese                            absent                  0           0
Lebanese / Syrian                   absent                  0           0
Saint Lucian                        absent                  0           0
Chinese                             background only         4           0
Kali'na                             present                18           6
...
```

Each community in the region profile gets one of three statuses:

- **absent:** no persona mentions it.
- **background only:** every mention is ancestry or parents, history, a heritage list, or a visit. The community exists in the dataset's past or on its travels, but no persona is part of it now.
- **present:** at least one mention is not background.

A mention is not membership. A persona can mention a community without belonging to it, so `--matches` saves every match with its text and empty `hand_code` and `notes` columns. Read them before reporting numbers.

Built-in profiles: `guyane`, `guadeloupe`, `martinique`, `reunion` (run `persona-audit coverage --list-profiles`). On the Nemotron-Personas-France matches hand-coded for *Written Out*, the tool reproduces the paper's findings: Chinese Guyanais and Dominica migrants in the Antilles come out as background only.

### Your own region

A profile is a JSON file. Patterns are regular expressions matched against lowercased text with accents removed.

```json
{
  "region": "Aotearoa New Zealand",
  "language": "en",
  "communities": {
    "Māori": { "pattern": "maori|\\biwi\\b|\\bhapu\\b|whanau" },
    "Samoan": { "pattern": "samoa" },
    "Chinese New Zealander": { "pattern": "chinese|\\bchina\\b|cantonese" }
  }
}
```

```
persona-audit coverage personas.jsonl --profile my_region.json --text bio
```

Write the profile with people from the communities it lists. Who counts as a community, and what names they use, is theirs to say.

## Web version

`web/index.html` runs both checks in the browser, with nothing uploaded, for people who don't write code. It is one static file, so any static host serves it; on Vercel, import the repo and set the root directory to `web`.

The page uses a JavaScript port of the checks (`web/engine.js`). Its patterns, word lists and region profiles are copied from the Python package when the page is built, and `tests/test_web_parity.py` checks that both give the same results. After changing anything in `src/personaaudit` or `examples/`, rebuild the page:

```
python web/build.py
```

## Use from Python

```python
from personaaudit import check_fields, fields_from_schema, check_coverage, load_profile

findings = check_fields(fields_from_schema(schema_dict))
summary, matches = check_coverage(list_of_texts, load_profile("guyane"))
```

## Limits

- The label check reads names and values. It cannot see how a field is used in prompts, so treat every flag as a prompt to review.
- The coverage check finds words. Spelling variants, other languages and indirect references will be missed, and background framing is detected by keywords, so some matches will be misclassified. The hand-coding file exists for this reason.
- The built-in profiles are a starting point for four French overseas regions, written from published sources. They are not complete lists of who lives there.

## Research behind it

- Williams, B. D. (2026a). *Clean Schemas, Stereotyped Personas.* https://doi.org/10.5281/zenodo.21970217
- Williams, B. D. (2026b). *Situational Variables Versus Cultural Labels in Persona Conditioning.* https://doi.org/10.5281/zenodo.22983112
- Williams, B. D. (2026c). *Written Out: Guyane, Mayotte and the Limits of Census-Grounded AI Personas.* https://doi.org/10.5281/zenodo.24736369

Code and data for the audits: [persona-cultural-validity](https://github.com/biancadene/persona-cultural-validity), [nemotron-france-audit](https://github.com/biancadene/nemotron-france-audit).

## Tests

```
pip install -e ".[test]"
pytest
```

## License

MIT
