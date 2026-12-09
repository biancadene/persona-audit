"""persona-audit: check AI persona datasets for cultural labels and missing communities."""

from .coverage import check_coverage, list_profiles, load_profile
from .labels import check_fields, fields_from_records, fields_from_schema

__version__ = "0.1.0"
__all__ = [
    "check_fields", "fields_from_schema", "fields_from_records",
    "check_coverage", "load_profile", "list_profiles",
]
