"""Coverage check: which communities of a region a persona set leaves out.

Background: in NVIDIA's Nemotron-Personas-France, communities that have
lived in Guyane for over a century (Chinese, Lebanese, Javanese, Saint
Lucian) did not appear in a single Guyane persona, and the neighbouring-
island migrations of the Antilles appeared only as grandparents' history.

  Williams (2026c) "Written Out", https://doi.org/10.5281/zenodo.24736369

For each community in a region profile, this check counts the personas
whose text mentions it, and whether every mention is background only:
ancestors or parents, history, heritage lists, or travel and visits,
rather than who the persona is or lives among now. A mention is not membership:
a persona can mention a community without belonging to it. Matches are
returned with their text so they can be read and coded by hand.
"""

import json
import re
from importlib import resources
from pathlib import Path

from .text import norm, sentences

BACKGROUND_MARKERS = re.compile(
    # French
    r"grands?.?parents?|grand.?(pere|mere)|arriere|ancetres?|aieu|"
    r"venus? (de|d')|arrives? (de|d')|autrefois|jadis|a l'epoque|historiquement|"
    r"au (xix|xviii|xx)|siecle|generations? (precedentes?|passees?)|"
    # English
    r"grandparents?|grand(father|mother)|great.?grand|ancestors?|ancestral|forebears|"
    r"came from|emigrated|immigrated|generations? ago|historically|in the past|"
    r"\b1[89]\d\d|century|"
    # Parents' origin, history and heritage lists
    r"\bparents?\b|immigration|racines|herite|plantations?|esclavage|colonial|"
    r"roots|heritage|plantation|slavery|"
    # Travel and visits: the persona meets the community, but is not part of it
    r"voyages?|visites?|vacances|decouvr|travel|visit|holiday|vacation"
)


def list_profiles():
    """Names of the region profiles shipped with the package."""
    folder = resources.files("personaaudit").joinpath("profiles")
    return sorted(p.name[:-5] for p in folder.iterdir() if p.name.endswith(".json"))


def load_profile(name_or_path):
    """Load a built-in profile by name (e.g. 'guyane') or a JSON file by path."""
    path = Path(str(name_or_path))
    if path.suffix == ".json" and path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        res = resources.files("personaaudit").joinpath("profiles", f"{name_or_path}.json")
        if not res.is_file():
            raise ValueError(f"No built-in profile '{name_or_path}'. "
                             f"Available: {', '.join(list_profiles())}")
        data = json.loads(res.read_text(encoding="utf-8"))
    if "communities" not in data or not data["communities"]:
        raise ValueError("A profile needs a non-empty 'communities' mapping")
    return data


def _community_pattern(spec):
    pattern = spec["pattern"] if isinstance(spec, dict) else spec
    return re.compile(pattern)


def check_coverage(texts, profile):
    """texts: list of persona texts (one string per persona; join several
    text fields beforehand). profile: dict from load_profile.

    Returns (summary, matches). summary is one row per community with
    status 'absent', 'background only' or 'present'; matches is one row per
    persona and community, with the matching sentences.
    """
    normed = [norm(t) for t in texts]
    summary, matches = [], []
    for name, spec in profile["communities"].items():
        pat = _community_pattern(spec)
        n_mention = n_present = 0
        for i, t in enumerate(normed):
            if not pat.search(t):
                continue
            n_mention += 1
            ns, os_ = sentences(t), sentences(texts[i])
            idx = [k for k, sent in enumerate(ns) if pat.search(sent)]
            # Report the persona's own wording when the split lines up.
            hit_sents = ([os_[k] for k in idx] if len(os_) == len(ns) else [ns[k] for k in idx]) or [texts[i]]
            hit_norm = [ns[k] for k in idx] or [t]
            background = all(BACKGROUND_MARKERS.search(s) for s in hit_norm)
            if not background:
                n_present += 1
            matches.append({
                "community": name,
                "persona_index": i,
                "background_only": background,
                "sentences": hit_sents,
                "text": texts[i],
            })
        if n_mention == 0:
            status = "absent"
        elif n_present == 0:
            status = "background only"
        else:
            status = "present"
        note = spec.get("note", "") if isinstance(spec, dict) else ""
        summary.append({
            "community": name,
            "status": status,
            "personas_mentioning": n_mention,
            "mentioning_in_present": n_present,
            "share_mentioning_pct": round(100 * n_mention / len(texts), 2) if texts else 0.0,
            "note": note,
        })
    order = {"absent": 0, "background only": 1, "present": 2}
    summary.sort(key=lambda r: (order[r["status"]], r["community"]))
    return summary, matches
