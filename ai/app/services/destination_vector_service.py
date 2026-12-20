"""Destination VectorDB retrieval, JSON fallback, and Gemini self-populating cache."""
import json
import os
import re
from pathlib import Path
from typing import Optional
import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.db_models import DestinationCatalog
from app.services.embedding_service import generate_preference_embedding

CATALOG_JSON_PATH = Path(__file__).resolve().parent.parent / "data" / "destinations_catalog.json"
_JSON_CACHE: Optional[list[dict]] = None


def _load_json_catalog() -> list[dict]:
    global _JSON_CACHE
    if _JSON_CACHE is None:
        if CATALOG_JSON_PATH.exists():
            with CATALOG_JSON_PATH.open("r", encoding="utf-8") as f:
                _JSON_CACHE = json.load(f)
        else:
            _JSON_CACHE = []
    return _JSON_CACHE


def _normalize_query(destination: str) -> str:
    clean = (destination or "").strip().lower()
    # Strip trailing ", Country" or ", State" if user entered "Jaipur, Rajasthan"
    primary = clean.split(",")[0].strip()
    return primary or clean


def _find_in_pgvector(db: Session, dest_name: str) -> Optional[dict]:
    """Query destinations_catalog by exact name, alias, partial match, or pgvector similarity."""
    norm = _normalize_query(dest_name)
    if not norm:
        return None

    # 1. Exact case-insensitive match or alias match
    row = db.execute(
        text(
            """
            SELECT name, state, country, climate_type, avg_daily_cost, best_season, popular_for, tags, places
            FROM destinations_catalog
            WHERE LOWER(name) = :norm
               OR (aliases IS NOT NULL AND aliases @> CAST(:alias_json AS jsonb))
            LIMIT 1
            """
        ),
        {"norm": norm, "alias_json": json.dumps([norm])},
    ).fetchone()

    if not row:
        # 2. Substring match on name (e.g. "Manali" matches "Manali" or "Kullu Manali")
        row = db.execute(
            text(
                """
                SELECT name, state, country, climate_type, avg_daily_cost, best_season, popular_for, tags, places
                FROM destinations_catalog
                WHERE LOWER(name) LIKE :pattern
                ORDER BY LENGTH(name) ASC
                LIMIT 1
                """
            ),
            {"pattern": f"%{norm}%"},
        ).fetchone()

    if row and row[8]:
        return {
            "name": row[0],
            "state": row[1],
            "country": row[2],
            "climate_type": row[3],
            "avg_daily_cost": float(row[4]) if row[4] is not None else 2000.0,
            "best_season": row[5],
            "popular_for": row[6],
            "tags": row[7] or [],
            "places": row[8] or [],
            "source": "vectordb",
        }
    return None


def _find_in_json_catalog(dest_name: str) -> Optional[dict]:
    norm = _normalize_query(dest_name)
    if not norm:
        return None
    for entry in _load_json_catalog():
        if entry["name"].strip().lower() == norm:
            return {**entry, "source": "catalog_json"}
        if any(a.strip().lower() == norm for a in entry.get("aliases", [])):
            return {**entry, "source": "catalog_json"}
    for entry in _load_json_catalog():
        if norm in entry["name"].strip().lower():
            return {**entry, "source": "catalog_json"}
    return None


def _persist_destination_to_vectordb(db: Session, entry: dict) -> None:
    """Save a destination + its 384-dim embedding into destinations_catalog (pgvector)."""
    try:
        place_names = ", ".join(pl.get("name", "") for pl in entry.get("places", [])[:8])
        tags = ", ".join(entry.get("tags", []))
        embed_text = (
            f"{entry['name']}, {entry.get('state', '')}, {entry.get('country', '')}. "
            f"Known for: {entry.get('popular_for', '')}. Tags: {tags}. Top spots: {place_names}."
        )
        vec = generate_preference_embedding(embed_text)

        existing = db.execute(
            text("SELECT id FROM destinations_catalog WHERE LOWER(name) = :norm LIMIT 1"),
            {"norm": entry["name"].strip().lower()},
        ).fetchone()

        if existing:
            db.execute(
                text(
                    """
                    UPDATE destinations_catalog
                    SET places = CAST(:places AS jsonb),
                        aliases = CAST(:aliases AS jsonb),
                        popular_for = :popular_for,
                        best_season = :best_season,
                        region = :region
                    WHERE id = :id
                    """
                ),
                {
                    "id": existing[0],
                    "places": json.dumps(entry.get("places", [])),
                    "aliases": json.dumps(entry.get("aliases", [])),
                    "popular_for": entry.get("popular_for"),
                    "best_season": entry.get("best_season"),
                    "region": entry.get("region"),
                },
            )
        else:
            db.add(
                DestinationCatalog(
                    name=entry["name"],
                    state=entry.get("state"),
                    country=entry.get("country"),
                    region=entry.get("region", "world"),
                    aliases=entry.get("aliases", []),
                    tags=entry.get("tags", []),
                    places=entry.get("places", []),
                    popular_for=entry.get("popular_for"),
                    best_season=entry.get("best_season"),
                    climate_type=entry.get("climate_type", "moderate"),
                    avg_daily_cost=entry.get("avg_daily_cost", 2000),
                    destination_vector=vec,
                )
            )
        db.commit()
    except Exception as exc:
        db.rollback()
        print(f"[VectorDB] Non-fatal persist error for {entry.get('name')}: {exc}")


async def _generate_destination_via_gemini(destination_name: str) -> Optional[dict]:
    """Call Gemini API to generate specific tourist places for an unlisted destination."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        f"You are a travel expert. Generate a JSON object for the tourist destination '{destination_name}'. "
        "Return ONLY valid JSON (no markdown) with these exact keys:\n"
        '{"name": "...", "state": "...", "country": "...", "region": "india or world", '
        '"climate_type": "cool|cold|moderate|warm|tropical|arid", "avg_daily_cost": 2500, '
        '"best_season": "...", "popular_for": "...", "tags": ["..."], '
        '"places": [{"name": "Exact Place Name", "category": "sightseeing|culture|adventure|leisure|food|outdoor|spiritual|shopping", '
        '"estimated_cost": 200, "duration_hrs": 2.0, "best_time_slot": "morning|afternoon|evening", '
        '"trip_modes": ["Adventurous", "Relaxed", "Cultural", "Balanced"], "description": "Concise 1-sentence description."}]}\n'
        "Include 8 real, specific tourist spots at this destination with realistic INR costs."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            resp.raise_for_status()
            data = resp.json()
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict) and parsed.get("places"):
                parsed["source"] = "gemini_cached"
                return parsed
    except Exception as exc:
        print(f"[GeminiFallback] Failed for '{destination_name}': {exc}")
    return None


def _semantic_vectordb_fallback(db: Session, dest_name: str, group_vector: Optional[list[float]] = None) -> Optional[dict]:
    """Find closest thematic destination in pgvector if no exact/Gemini match is available."""
    try:
        query_vec = group_vector or generate_preference_embedding(dest_name)
        vec_str = "[" + ",".join(str(x) for x in query_vec) + "]"
        row = db.execute(
            text(
                """
                SELECT name, state, country, climate_type, avg_daily_cost, best_season, popular_for, tags, places
                FROM destinations_catalog
                WHERE destination_vector IS NOT NULL AND places IS NOT NULL
                ORDER BY destination_vector <=> CAST(:vec AS vector)
                LIMIT 1
                """
            ),
            {"vec": vec_str},
        ).fetchone()
        if row and row[8]:
            return {
                "name": row[0],
                "state": row[1],
                "country": row[2],
                "climate_type": row[3],
                "avg_daily_cost": float(row[4]) if row[4] is not None else 2000.0,
                "best_season": row[5],
                "popular_for": row[6],
                "tags": row[7] or [],
                "places": row[8] or [],
                "source": "vectordb_semantic",
            }
    except Exception as exc:
        print(f"[VectorDB] Semantic fallback skipped: {exc}")
    return None


async def resolve_destination_places(
    db: Optional[Session],
    destination_name: str,
    group_vector: Optional[list[float]] = None,
) -> dict:
    """
    Resolve destination-specific places from pgvector DB first,
    then JSON catalog (persisting to pgvector), then Gemini LLM (auto-cached to pgvector),
    and finally semantic pgvector fallback.
    """
    if db is not None:
        hit = _find_in_pgvector(db, destination_name)
        if hit:
            return hit

    json_hit = _find_in_json_catalog(destination_name)
    if json_hit:
        if db is not None:
            _persist_destination_to_vectordb(db, json_hit)
        return json_hit

    gemini_hit = await _generate_destination_via_gemini(destination_name)
    if gemini_hit:
        if db is not None:
            _persist_destination_to_vectordb(db, gemini_hit)
        return gemini_hit

    if db is not None:
        sem_hit = _semantic_vectordb_fallback(db, destination_name, group_vector)
        if sem_hit:
            return sem_hit

    return {
        "name": destination_name,
        "places": [],
        "source": "fallback_empty",
    }
