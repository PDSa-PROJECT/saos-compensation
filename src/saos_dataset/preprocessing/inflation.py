"""Conversion of PLN amounts between yearly price levels using the GUS consumer price index."""

import csv
import warnings
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import requests

from saos_dataset.clients.api import fetch_annual_cpi
from .transforms.numeric import numeric_values

# stat.gov.pl, "Roczne wskaźniki cen towarów i usług konsumpcyjnych od 1950 r."; previous year = 100.
CPI_PATH = Path(__file__).with_name("cpi_gus_annual.csv")


@lru_cache(maxsize=1)
def annual_cpi():
    """Read the saved annual indices, downloading them when a completed year is missing.

    args:
        None.

    returns:
        Mapping from year to its price index, with the previous year equal to 100.
    """
    with CPI_PATH.open(encoding="utf-8") as source:
        table = {int(row["year"]): float(row["cpi_previous_year_100"]) for row in csv.DictReader(source)}
    if max(table) < date.today().year - 1:
        try:
            table.update(fetch_annual_cpi())
        except (requests.RequestException, ValueError) as error:
            warnings.warn(f"GUS CPI download failed; years after {max(table)} are estimated: {error}", stacklevel=2)
    if sorted(table) != list(range(min(table), max(table) + 1)):
        raise ValueError("CPI years must be consecutive")
    return table


def last_cpi_year():
    """Find the newest year with a published index.

    args:
        None.

    returns:
        Year; price levels of later years are estimates.
    """
    return max(annual_cpi())


def price_factor(from_year, to_year):
    """Return the multiplier between the price levels of two years.

    args:
        from_year: Year in whose prices an amount is expressed.
        to_year: Year of the requested price level.

    returns:
        Multiplier. Years after the last published index repeat its annual rate.
    """
    cpi = annual_cpi()
    first, last = min(cpi), max(cpi)
    for year in (from_year, to_year):
        if isinstance(year, bool) or not isinstance(year, (int, np.integer)) or year < first:
            raise ValueError(f"Price level requires an integer year from {first}: {year!r}")
    start, end = sorted((int(from_year), int(to_year)))
    factor = 1.0
    for year in range(start + 1, end + 1):
        factor *= cpi[min(year, last)] / 100
    return factor if from_year <= to_year else 1 / factor


def adjust_prices(amounts, from_years, to_year):
    """Express amounts from different years at one price level.

    args:
        amounts: Nonnegative PLN amounts, including numeric strings.
        from_years: Year of each amount, in the same order.
        to_year: Year of the common price level.

    returns:
        One-dimensional float array in to_year prices.
    """
    values = numeric_values(amounts, monetary=True).ravel()
    if len(values) != len(from_years):
        raise ValueError("Each amount requires its year")
    return values * np.array([price_factor(year, to_year) for year in from_years])
