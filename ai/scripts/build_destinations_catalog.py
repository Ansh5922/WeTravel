"""Compile regional destination modules into ai/app/data/destinations_catalog.json."""
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
AI_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from catalog_data.india_north_1 import INDIA_NORTH_1
from catalog_data.india_north_2 import INDIA_NORTH_2
from catalog_data.india_west_central import INDIA_WEST_CENTRAL
from catalog_data.india_south_east import INDIA_SOUTH_EAST
from catalog_data.world_asia_mideast import WORLD_ASIA_MIDEAST
from catalog_data.world_europe_americas_africa_oceania import WORLD_REST


def main() -> None:
    all_entries = (
        INDIA_NORTH_1
        + INDIA_NORTH_2
        + INDIA_WEST_CENTRAL
        + INDIA_SOUTH_EAST
        + WORLD_ASIA_MIDEAST
        + WORLD_REST
    )

    seen: set[str] = set()
    catalog: list[dict] = []
    for entry in all_entries:
        key = entry["name"].strip().lower()
        if key in seen:
            continue
        seen.add(key)
        assert len(entry.get("places", [])) >= 5, f"{entry['name']} has < 5 places"
        catalog.append(entry)

    india_count = sum(1 for d in catalog if d["region"] == "india")
    world_count = sum(1 for d in catalog if d["region"] == "world")
    total_places = sum(len(d["places"]) for d in catalog)

    out_path = AI_ROOT / "app" / "data" / "destinations_catalog.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    print(
        f"[CatalogBuilder] Wrote {len(catalog)} destinations "
        f"(India: {india_count}, World: {world_count}, Total places: {total_places}) -> {out_path}"
    )


if __name__ == "__main__":
    main()
