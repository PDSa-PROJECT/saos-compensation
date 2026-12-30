"""Fixed preprocessing rules, independent of model feature selection."""

TEXT_FIELDS = ("cause", "damage", "limitations")
MISSING_TEXT = (None, "not_available", "brak informacji")
FIELD_RULES = {
    "court_type": {"type": "categorical", "unknown": "ignore"},
    "judgment_year": {"type": "numeric", "transform": "year_digits", "scaling": "none", "missing": "error"},
    "injured_party_count": {"type": "numeric", "transform": "identity", "scaling": "none", "missing": "error"},
    "injured_party_count_missing": {"type": "numeric", "transform": "identity", "scaling": "none", "missing": "error"},
    "proceeding": {"type": "categorical", "unknown": "ignore"},
    "prior_payment": {"type": "numeric", "transform": "log1p", "scaling": "robust", "missing": "error"},
    "instance": {"type": "categorical", "unknown": "ignore"},
    "court_locality_size": {"type": "categorical", "unknown": "ignore"},
}
TARGET_RULE = {"transform": "log1p", "scaling": "none"}
