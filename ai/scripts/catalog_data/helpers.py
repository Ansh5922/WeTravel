"""Shared helpers for building curated destination entries."""


def p(
    name: str,
    category: str = "sightseeing",
    cost: int = 200,
    hrs: float = 2.0,
    slot: str = "morning",
    modes: list[str] | None = None,
    desc: str = "",
) -> dict:
    """Create a structured tourist place entry."""
    if modes is None:
        mode_map = {
            "adventure": ["Adventurous", "Balanced"],
            "outdoor": ["Adventurous", "Balanced", "Relaxed"],
            "culture": ["Cultural", "Balanced"],
            "spiritual": ["Cultural", "Relaxed"],
            "sightseeing": ["Cultural", "Balanced", "Relaxed"],
            "leisure": ["Relaxed", "Balanced"],
            "food": ["Cultural", "Relaxed", "Balanced"],
            "shopping": ["Relaxed", "Balanced"],
        }
        modes = mode_map.get(category, ["Balanced"])

    return {
        "name": name,
        "category": category,
        "estimated_cost": cost,
        "duration_hrs": hrs,
        "best_time_slot": slot,
        "trip_modes": modes,
        "description": desc or f"Explore {name}.",
    }


def dest(
    name: str,
    state: str,
    country: str,
    region: str,
    climate: str,
    daily_cost: int,
    season: str,
    popular_for: str,
    tags: list[str],
    places: list[dict],
    aliases: list[str] | None = None,
) -> dict:
    """Create a structured destination catalog entry."""
    return {
        "name": name,
        "state": state,
        "country": country,
        "region": region,
        "aliases": aliases or [],
        "climate_type": climate,
        "avg_daily_cost": daily_cost,
        "best_season": season,
        "popular_for": popular_for,
        "tags": tags,
        "places": places,
    }
