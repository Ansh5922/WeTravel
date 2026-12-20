"""Seed destinations_catalog (pgvector) from ai/app/data/destinations_catalog.json."""
import json
import sys
from pathlib import Path
from sqlalchemy import text

AI_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AI_ROOT))

from app.core.database import SessionLocal
from app.models.db_models import DestinationCatalog
from app.services.embedding_service import generate_preference_embedding


def build_embedding_text(entry: dict) -> str:
    place_names = ", ".join(pl["name"] for pl in entry.get("places", [])[:8])
    tags = ", ".join(entry.get("tags", []))
    return (
        f"{entry['name']}, {entry.get('state', '')}, {entry.get('country', '')}. "
        f"Climate: {entry.get('climate_type', '')}. Season: {entry.get('best_season', '')}. "
        f"Known for: {entry.get('popular_for', '')}. Tags: {tags}. Top spots: {place_names}."
    )


def seed_destinations(batch_size: int = 50, force_refresh: bool = False) -> dict:
    catalog_path = AI_ROOT / "app" / "data" / "destinations_catalog.json"
    if not catalog_path.exists():
        raise FileNotFoundError(f"Catalog JSON not found at {catalog_path}")

    with catalog_path.open("r", encoding="utf-8") as f:
        entries = json.load(f)

    db = SessionLocal()
    inserted = 0
    updated = 0
    try:
        existing_rows = {
            row[0].strip().lower(): row[1]
            for row in db.execute(text("SELECT name, id FROM destinations_catalog")).fetchall()
        }

        for idx, entry in enumerate(entries, start=1):
            key = entry["name"].strip().lower()
            if key in existing_rows and not force_refresh:
                # Ensure places metadata is populated even if row existed from earlier seed
                db.execute(
                    text(
                        """
                        UPDATE destinations_catalog
                        SET region = COALESCE(region, :region),
                            aliases = COALESCE(aliases, CAST(:aliases AS jsonb)),
                            places = COALESCE(places, CAST(:places AS jsonb)),
                            popular_for = COALESCE(popular_for, :popular_for),
                            best_season = COALESCE(best_season, :best_season)
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": existing_rows[key],
                        "region": entry.get("region"),
                        "aliases": json.dumps(entry.get("aliases", [])),
                        "places": json.dumps(entry.get("places", [])),
                        "popular_for": entry.get("popular_for"),
                        "best_season": entry.get("best_season"),
                    },
                )
                updated += 1
                continue

            vec = generate_preference_embedding(build_embedding_text(entry))
            if key in existing_rows:
                row = db.query(DestinationCatalog).filter(DestinationCatalog.id == existing_rows[key]).first()
                if row:
                    row.state = entry.get("state")
                    row.country = entry.get("country")
                    row.region = entry.get("region")
                    row.aliases = entry.get("aliases", [])
                    row.tags = entry.get("tags", [])
                    row.places = entry.get("places", [])
                    row.popular_for = entry.get("popular_for")
                    row.best_season = entry.get("best_season")
                    row.climate_type = entry.get("climate_type")
                    row.avg_daily_cost = entry.get("avg_daily_cost")
                    row.destination_vector = vec
                    updated += 1
            else:
                db.add(
                    DestinationCatalog(
                        name=entry["name"],
                        state=entry.get("state"),
                        country=entry.get("country"),
                        region=entry.get("region"),
                        aliases=entry.get("aliases", []),
                        tags=entry.get("tags", []),
                        places=entry.get("places", []),
                        popular_for=entry.get("popular_for"),
                        best_season=entry.get("best_season"),
                        climate_type=entry.get("climate_type"),
                        avg_daily_cost=entry.get("avg_daily_cost"),
                        destination_vector=vec,
                    )
                )
                inserted += 1

            if idx % batch_size == 0:
                db.commit()
                print(f"[VectorDB Seeder] Processed {idx}/{len(entries)} destinations...")

        db.commit()
        print(f"[VectorDB Seeder] Complete: {inserted} inserted, {updated} updated.")
        return {"total": len(entries), "inserted": inserted, "updated": updated}
    finally:
        db.close()


if __name__ == "__main__":
    force = "--force" in sys.argv
    seed_destinations(force_refresh=force)
