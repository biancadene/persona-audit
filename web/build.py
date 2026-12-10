"""Build web/index.html from web/template.html.

Copies the patterns, word lists and region profiles out of the Python
package, plus the example files, so the page uses the same rules as the
package. Run it after changing anything in src/personaaudit or examples/:

    python web/build.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from personaaudit import coverage, labels, list_profiles, load_profile  # noqa: E402


def config():
    return {
        "patterns": {
            "orientation": labels.ORIENTATION.pattern,
            "broad_group": labels.BROAD_GROUP.pattern,
            "nationality": labels.NATIONALITY.pattern,
            "background": coverage.BACKGROUND_MARKERS.pattern,
        },
        "identity_prefixes": list(labels.IDENTITY_PREFIXES),
        "identity_words": sorted(labels.IDENTITY_WORDS),
        "language_words": sorted(labels.LANGUAGE_WORDS),
        "reasons": labels.REASONS,
        "suggestion": labels.SUGGESTION,
        "language_suggestion": labels.LANGUAGE_SUGGESTION,
        "profiles": {name: load_profile(name) for name in list_profiles()},
    }


def build():
    web = ROOT / "web"
    page = (web / "template.html").read_text(encoding="utf-8")
    examples = {
        "schema": (ROOT / "examples" / "schema.json").read_text(encoding="utf-8"),
        "personas": (ROOT / "examples" / "personas_guyane.csv").read_text(encoding="utf-8"),
    }
    def js(obj):  # safe inside a <script> element
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    page = page.replace("/*PA_ENGINE*/", (web / "engine.js").read_text(encoding="utf-8"))
    page = page.replace("/*PA_CONFIG*/", "const PA_CONFIG = " + js(config()) + ";")
    page = page.replace("/*PA_EXAMPLES*/", "const PA_EXAMPLES = " + js(examples) + ";")
    (web / "index.html").write_text(page, encoding="utf-8")
    print("wrote web/index.html")


if __name__ == "__main__":
    build()
