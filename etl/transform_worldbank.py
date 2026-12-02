"""Transform cached World Bank JSON files into normalized country & observation tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl.json_types import read_json_records, require_keys

# UN M49 geoscheme subregions for all 48 World Bank Sub-Saharan Africa (SSF) economies.
# Note: World Bank includes Sudan (SDN) in SSF (whereas UN M49 places it in Northern Africa);
# for SSA malaria epidemiology it is grouped here with East Africa / Horn of Africa.
SSF_SUBREGION_MAP: dict[str, str] = {
    # West Africa (16)
    "BEN": "West Africa",
    "BFA": "West Africa",
    "CIV": "West Africa",
    "CPV": "West Africa",
    "GHA": "West Africa",
    "GIN": "West Africa",
    "GMB": "West Africa",
    "GNB": "West Africa",
    "LBR": "West Africa",
    "MLI": "West Africa",
    "MRT": "West Africa",
    "NER": "West Africa",
    "NGA": "West Africa",
    "SEN": "West Africa",
    "SLE": "West Africa",
    "TGO": "West Africa",
    # Central Africa (9)
    "AGO": "Central Africa",
    "CAF": "Central Africa",
    "CMR": "Central Africa",
    "COD": "Central Africa",
    "COG": "Central Africa",
    "GAB": "Central Africa",
    "GNQ": "Central Africa",
    "STP": "Central Africa",
    "TCD": "Central Africa",
    # East Africa (18)
    "BDI": "East Africa",
    "COM": "East Africa",
    "ERI": "East Africa",
    "ETH": "East Africa",
    "KEN": "East Africa",
    "MDG": "East Africa",
    "MOZ": "East Africa",
    "MUS": "East Africa",
    "MWI": "East Africa",
    "RWA": "East Africa",
    "SDN": "East Africa",
    "SOM": "East Africa",
    "SSD": "East Africa",
    "SYC": "East Africa",
    "TZA": "East Africa",
    "UGA": "East Africa",
    "ZMB": "East Africa",
    "ZWE": "East Africa",
    # Southern Africa (5)
    "BWA": "Southern Africa",
    "LSO": "Southern Africa",
    "NAM": "Southern Africa",
    "SWZ": "Southern Africa",
    "ZAF": "Southern Africa",
}


def transform_worldbank_countries(
    path: Path,
    *,
    region_id: str | None = "SSF",
) -> pd.DataFrame:
    """Build the clean country dimension table from World Bank ``countries.json``.

    Drops aggregates (where ``region.value == "Aggregates"`` or ``region.id == "NA"``).
    By default filters to World Bank Sub-Saharan Africa (``region_id="SSF"``) and
    attaches the UN geoscheme ``subregion`` column.
    """
    records = read_json_records(path)
    require_keys(
        records,
        ("id", "iso2Code", "name", "region", "incomeLevel"),
        source_label=str(path),
    )

    rows: list[dict[str, str | None]] = []
    for rec in records:
        region_obj = rec.get("region") or {}
        income_obj = rec.get("incomeLevel") or {}
        reg_id = str(region_obj.get("id", "")).strip()
        reg_name = str(region_obj.get("value", "")).strip()

        # Drop World Bank aggregates ("World", "Sub-Saharan Africa", etc.)
        if reg_name == "Aggregates" or reg_id in ("", "NA"):
            continue

        if region_id is not None and reg_id != region_id:
            continue

        iso3 = str(rec["id"]).strip().upper()
        iso2_raw = rec.get("iso2Code")
        iso2 = str(iso2_raw).strip().upper() if iso2_raw else None
        if iso2 == "":
            iso2 = None

        income_name = str(income_obj.get("value", "")).strip() or None
        rows.append(
            {
                "iso3": iso3,
                "iso2": iso2,
                "name": str(rec["name"]).strip(),
                "region": reg_name or None,
                "subregion": SSF_SUBREGION_MAP.get(iso3),
                "income_group": income_name,
            }
        )

    return pd.DataFrame(rows)


def transform_worldbank_file(path: Path, code: str) -> pd.DataFrame:
    """Turn a cached World Bank indicator JSON file into a normalized DataFrame."""
    records = read_json_records(path)
    if not records:
        return pd.DataFrame(
            columns=[
                "country_iso3",
                "indicator_code",
                "year",
                "sex",
                "value",
                "value_low",
                "value_high",
            ]
        )

    require_keys(
        records,
        ("countryiso3code", "date", "value"),
        source_label=str(path),
    )
    raw = pd.DataFrame(records)
    return pd.DataFrame(
        {
            "country_iso3": raw["countryiso3code"],
            "indicator_code": code,
            "year": raw["date"],
            "sex": None,
            "value": raw["value"],
            "value_low": None,
            "value_high": None,
        }
    )
