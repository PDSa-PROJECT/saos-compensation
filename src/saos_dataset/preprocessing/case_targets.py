"""Prepare reproducible case targets in a fixed price year."""

import csv
import math
from pathlib import Path


REFERENCE_YEAR = 2025


def load_price_indices(path):
    """Load a GUS or forecast snapshot with no implicit rate assumptions.

    args:
        path: CSV with year and cpi_previous_year_100 columns.
    returns:
        Annual price indices keyed by year.
    """
    indices = {}
    with Path(path).open(encoding='utf-8', newline='') as source:
        for row in csv.DictReader(source):
            year, rate = int(row['year']), float(row['cpi_previous_year_100'])
            if year in indices or not math.isfinite(rate) or rate <= 0:
                raise ValueError(f'Invalid or duplicate CPI index for {year}')
            indices[year] = rate
    if not indices:
        raise ValueError('CPI snapshot is empty')
    return indices


def prepare_case_targets(cases, actual, forecast):
    """Apply CPI before log1p without altering the nominal case awards.

    args:
        cases: Case rows with nominal awards and award years.
        actual: Published GUS indices keyed by year.
        forecast: Explicit forecast indices keyed by year.
    returns:
        Case IDs, adjusted amounts, model targets and estimation flags.
    """
    rates = {**forecast, **actual}
    if REFERENCE_YEAR not in actual:
        raise ValueError('CPI snapshot must include actual CPI for 2025')
    factors = {}
    result = []
    for case in cases:
        year = case['judgment_year']
        if year not in factors:
            if year not in rates:
                raise ValueError(f'CPI snapshot does not cover {year}')
            start, end = sorted((year, REFERENCE_YEAR))
            years = range(start + 1, end + 1)
            missing = [item for item in years if item not in rates]
            if missing:
                raise ValueError(f'CPI snapshot has missing years: {missing}')
            factor = math.prod(rates[item] / 100 for item in years)
            factors[year] = (factor if year <= REFERENCE_YEAR else 1 / factor, any(item not in actual for item in years))
        factor, estimated = factors[year]
        amount = float(case['target_total_pln']) * factor
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError('Training cases must have a positive, finite award')
        result.append({'case_id': case['case_id'], 'award_2025_pln': amount,
                       'y': math.log1p(amount), 'forecast_used': estimated})
    return result
