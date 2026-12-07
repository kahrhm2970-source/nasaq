"""Validate and import the public-source staging dataset (data/public_sources/...).

Rules (handoff P0.4): every record keeps its provenance; nothing is marked verified;
price stays quote_required and availability unknown; an unproven integrated delivery is
stored as delivery='unknown'; portfolio entries without service codes are kept for display
but can never act as matching evidence (they have no services_portfolio rows).
Re-running the import updates records in place and never duplicates them.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

from nasaq_contract import catalog

DEFAULT_BUNDLE = Path(__file__).resolve().parents[3] / "data" / "public_sources" / "nasaq_data_v1"
PROVIDER_FIELDS = {"id", "name_ar", "provider_type", "sector_tags", "base_city", "service_area_cities",
                   "delivery_model", "service_codes", "project_type_tags", "portfolio_ids",
                   "price_status", "availability_status", "is_synthetic_demo"}
PORTFOLIO_FIELDS = {"id", "provider_id", "title_ar", "sector", "project_type", "service_codes",
                    "scope_ar", "delivered_end_to_end", "is_synthetic_demo"}
PRICE_STATUSES = {"quote_required"}
AVAILABILITY_STATUSES = {"unknown"}
VERIFICATIONS = {"self_reported"}


def load_bundle(path: str | Path = DEFAULT_BUNDLE) -> dict:
    path = Path(path)
    return {name: json.loads((path / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("providers", "portfolios", "services", "provenance")}


def validate_bundle(bundle: dict) -> list[str]:
    errors: list[str] = []
    codes = set(catalog.labels())
    bundle_codes = {row.get("code") for row in bundle["services"]}
    if bundle_codes != codes:
        errors.append(f"services.json differs from data/catalog/services.json: "
                      f"missing={sorted(codes - bundle_codes)} extra={sorted(bundle_codes - codes)}")
    providers = {}
    for row in bundle["providers"]:
        pid = row.get("id")
        if not isinstance(pid, str) or not pid.startswith("PUB-"):
            errors.append(f"provider id must be a PUB- string: {pid!r}")
            continue
        if pid in providers:
            errors.append(f"duplicate provider id {pid}")
        providers[pid] = row
        extra = set(row) - PROVIDER_FIELDS
        if extra:  # blocks contact details or other unreviewed personal fields
            errors.append(f"{pid}: unexpected fields {sorted(extra)}")
        missing = PROVIDER_FIELDS - set(row)
        if missing:
            errors.append(f"{pid}: missing fields {sorted(missing)}")
            continue
        if row["provider_type"] not in ("company", "freelancer"):
            errors.append(f"{pid}: invalid provider_type")
        if row["delivery_model"] not in ("end_to_end", "specialist", "unknown"):
            errors.append(f"{pid}: invalid delivery_model")
        if row["is_synthetic_demo"] is not False:
            errors.append(f"{pid}: public-source records must have is_synthetic_demo=false")
        if row["price_status"] not in PRICE_STATUSES:
            errors.append(f"{pid}: price_status must be one of {sorted(PRICE_STATUSES)}")
        if row["availability_status"] not in AVAILABILITY_STATUSES:
            errors.append(f"{pid}: availability_status must be one of {sorted(AVAILABILITY_STATUSES)}")
        for code in row["service_codes"]:
            if code not in codes:
                errors.append(f"{pid}: unknown service code {code}")
    portfolios = {}
    for row in bundle["portfolios"]:
        wid = row.get("id")
        if not isinstance(wid, str) or wid in portfolios or wid in providers:
            errors.append(f"invalid or duplicate portfolio id {wid!r}")
            continue
        portfolios[wid] = row
        missing = PORTFOLIO_FIELDS - set(row)
        if missing:
            errors.append(f"{wid}: missing fields {sorted(missing)}")
            continue
        owner = providers.get(row["provider_id"])
        if owner is None:
            errors.append(f"{wid}: unknown provider {row['provider_id']}")
        elif wid not in owner["portfolio_ids"]:
            errors.append(f"{wid}: not listed in {row['provider_id']}.portfolio_ids")
        if row["is_synthetic_demo"] is not False:
            errors.append(f"{wid}: public-source records must have is_synthetic_demo=false")
        if not isinstance(row["delivered_end_to_end"], bool):
            errors.append(f"{wid}: delivered_end_to_end must be boolean")
        for code in row["service_codes"]:
            if code not in codes:
                errors.append(f"{wid}: unknown service code {code}")
    for pid, row in providers.items():
        for wid in row.get("portfolio_ids", []):
            if wid not in portfolios:
                errors.append(f"{pid}: portfolio {wid} does not exist")
            elif portfolios[wid]["provider_id"] != pid:
                errors.append(f"{pid}: portfolio {wid} belongs to another provider")
    for rid in list(providers) + list(portfolios):
        source = bundle["provenance"].get(rid)
        if not isinstance(source, dict):
            errors.append(f"{rid}: missing provenance")
            continue
        if urlparse(str(source.get("source_url"))).scheme != "https":
            errors.append(f"{rid}: provenance source_url must be https")
        if source.get("verification") not in VERIFICATIONS:
            errors.append(f"{rid}: verification must be one of {sorted(VERIFICATIONS)}")
    return errors


def import_bundle(conn: sqlite3.Connection, bundle: dict) -> dict:
    """Upsert providers/portfolios. Caller owns the transaction. Raises ValueError if invalid."""
    errors = validate_bundle(bundle)
    if errors:
        raise ValueError("public bundle failed validation: " + "; ".join(errors))
    provenance = bundle["provenance"]
    clash = [row["id"] for row in conn.execute("SELECT id FROM providers WHERE source_kind != 'public_source'")
             if row["id"] in {p["id"] for p in bundle["providers"]}]
    if clash:
        raise ValueError(f"public ids collide with synthetic records: {clash}")
    types = {}
    for work in bundle["portfolios"]:
        types.setdefault(work["provider_id"], set()).add(work["project_type"])
    for p in bundle["providers"]:
        source = provenance[p["id"]]
        conn.execute(
            "INSERT INTO providers(id,name,city,model_delivery,price_min_sar,available_from_days,lead_time_days,"
            "tags_json,provider_type,price_status,availability_status,is_synthetic_demo,source_kind,source_url,verification) "
            "VALUES (?,?,?,?,NULL,NULL,NULL,?,?,?,?,0,'public_source',?,?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name, city=excluded.city, model_delivery=excluded.model_delivery, "
            "price_min_sar=NULL, available_from_days=NULL, lead_time_days=NULL, tags_json=excluded.tags_json, "
            "provider_type=excluded.provider_type, price_status=excluded.price_status, "
            "availability_status=excluded.availability_status, is_synthetic_demo=0, source_kind='public_source', "
            "source_url=excluded.source_url, verification=excluded.verification",
            (p["id"], p["name_ar"], p["base_city"], p["delivery_model"], json.dumps(p["project_type_tags"]),
             p["provider_type"], p["price_status"], p["availability_status"],
             source["source_url"], source["verification"]))
        for table in ("services_provider", "areas_service_provider", "types_project_provider"):
            conn.execute(f"DELETE FROM {table} WHERE provider_id=?", (p["id"],))
        conn.executemany("INSERT INTO services_provider VALUES (?,?)", [(p["id"], c) for c in p["service_codes"]])
        conn.executemany("INSERT INTO areas_service_provider VALUES (?,?)",
                         [(p["id"], c) for c in p["service_area_cities"]])
        conn.executemany("INSERT INTO types_project_provider VALUES (?,?)",
                         [(p["id"], t) for t in sorted(types.get(p["id"], []))])
        keep = set(p["portfolio_ids"])
        stale = [row["id"] for row in conn.execute("SELECT id FROM projects_portfolio WHERE provider_id=?", (p["id"],))
                 if row["id"] not in keep]
        conn.executemany("DELETE FROM projects_portfolio WHERE id=?", [(wid,) for wid in stale])
    for w in bundle["portfolios"]:
        source = provenance[w["id"]]
        conn.execute(
            "INSERT INTO projects_portfolio(id,provider_id,title,project_type,delivery,year,scope_ar,"
            "is_synthetic_demo,source_url,verification) VALUES (?,?,?,?,?,NULL,?,0,?,?) "
            "ON CONFLICT(id) DO UPDATE SET provider_id=excluded.provider_id, title=excluded.title, "
            "project_type=excluded.project_type, delivery=excluded.delivery, scope_ar=excluded.scope_ar, "
            "is_synthetic_demo=0, source_url=excluded.source_url, verification=excluded.verification",
            (w["id"], w["provider_id"], w["title_ar"], w["project_type"],
             "end_to_end" if w["delivered_end_to_end"] else "unknown", w["scope_ar"],
             source["source_url"], source["verification"]))
        conn.execute("DELETE FROM services_portfolio WHERE portfolio_id=?", (w["id"],))
        conn.executemany("INSERT INTO services_portfolio VALUES (?,?)", [(w["id"], c) for c in w["service_codes"]])
    return {"providers": len(bundle["providers"]), "portfolios": len(bundle["portfolios"]),
            "portfolios_without_service_codes": sum(not w["service_codes"] for w in bundle["portfolios"])}
