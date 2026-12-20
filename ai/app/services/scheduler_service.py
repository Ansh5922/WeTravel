from datetime import datetime, date, timedelta

ACTIVITY_CATALOG = {
    "manali": [
        {"name": "Solang Valley Snow Activities", "duration_hrs": 4, "cost": 600, "category": "adventure"},
        {"name": "Rohtang Pass Excursion", "duration_hrs": 6, "cost": 800, "category": "sightseeing"},
        {"name": "Old Manali Village Walk", "duration_hrs": 2, "cost": 0, "category": "culture"},
        {"name": "Hadimba Devi Temple", "duration_hrs": 1.5, "cost": 0, "category": "culture"},
        {"name": "Beas River Rafting", "duration_hrs": 3, "cost": 700, "category": "adventure"},
        {"name": "Naggar Castle Visit", "duration_hrs": 2, "cost": 100, "category": "sightseeing"},
        {"name": "Mall Road Shopping & Café", "duration_hrs": 2, "cost": 500, "category": "leisure"},
        {"name": "Paragliding at Solang", "duration_hrs": 2, "cost": 1200, "category": "adventure"},
        {"name": "Kullu Shawl Factory Tour", "duration_hrs": 1.5, "cost": 0, "category": "culture"},
        {"name": "Sunrise trek to Chika", "duration_hrs": 3, "cost": 200, "category": "adventure"},
    ],
    "default": [
        {"name": "City Heritage Walk", "duration_hrs": 2.5, "cost": 200, "category": "culture"},
        {"name": "Local Market Tour", "duration_hrs": 2, "cost": 300, "category": "leisure"},
        {"name": "Main Attraction Visit", "duration_hrs": 3, "cost": 400, "category": "sightseeing"},
        {"name": "Regional Cuisine Tasting", "duration_hrs": 1.5, "cost": 500, "category": "food"},
        {"name": "Nature Walk / Park", "duration_hrs": 2, "cost": 100, "category": "outdoor"},
        {"name": "Evening Cultural Show", "duration_hrs": 2.5, "cost": 600, "category": "culture"},
        {"name": "Day Trek / Hike", "duration_hrs": 5, "cost": 400, "category": "adventure"},
        {"name": "Boat Ride / Waterfront", "duration_hrs": 1.5, "cost": 300, "category": "leisure"},
    ],
}

PACE_SLOTS = {"slow": 2, "moderate": 3, "fast": 4}


def _build_data_sources(transport: dict, hotel: dict) -> dict:
    # Build data source transparency metadata for live versus simulated providers
    transport_src = transport.get("source", "mock")
    hotel_src = hotel.get("source", "mock")
    is_train = "trainNumber" in transport
    is_bus = "busOperator" in transport

    train_live = is_train and (transport_src == "railwayapi")
    hotel_live = (hotel_src == "booking")
    bus_live = is_bus and (transport_src not in ("mock", None))

    if train_live and hotel_live:
        status_label = "live"
        notice = "Live pricing: Hotels from Booking.com & Trains from IRCTC."
    elif hotel_live:
        status_label = "partial"
        notice = "Partial live: Hotels from Booking.com (Trains/buses are simulated)."
    elif train_live:
        status_label = "partial"
        notice = "Partial live: Trains from IRCTC (Hotels are simulated)."
    else:
        status_label = "mock"
        notice = "Simulated demo mode: Using mock data for transport and accommodation."

    return {
        "status": status_label,
        "isFullyLive": (hotel_live and (train_live or bus_live)),
        "hasLiveHotels": hotel_live,
        "hasLiveTrains": train_live,
        "hasLiveBuses": bus_live,
        "trains": "live (IRCTC)" if train_live else ("mock (simulated)" if is_train else "n/a"),
        "hotels": "live (Booking.com)" if hotel_live else "mock (simulated)",
        "buses": "live" if bus_live else ("mock (simulated)" if is_bus else "n/a"),
        "notice": notice,
    }


def _normalize_catalog_places(places: list[dict], destination: str) -> list[dict]:
    """Normalize VectorDB/Gemini place dicts into scheduler activity dicts."""
    normalized = []
    for item in places or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        normalized.append({
            "name": item["name"],
            "duration_hrs": float(item.get("duration_hrs") or 2.0),
            "cost": float(item.get("estimated_cost") if item.get("estimated_cost") is not None else item.get("cost", 200)),
            "category": str(item.get("category") or "sightseeing").lower(),
            "best_time_slot": str(item.get("best_time_slot") or "any").lower(),
            "trip_modes": [str(m).lower() for m in (item.get("trip_modes") or [])],
            "description": item.get("description") or f"Explore {item['name']} in {destination}.",
            "location": item.get("location") or destination,
        })
    return normalized


def _parse_start_minutes(start_time_str: str) -> int:
    """Parse 'HH:MM' into minutes since midnight, clamped between 05:00 and 13:00."""
    try:
        parts = str(start_time_str or "08:00").strip()[:5].split(":")
        mins = int(parts[0]) * 60 + int(parts[1])
        return max(5 * 60, min(mins, 13 * 60))
    except Exception:
        return 8 * 60


def _fmt_minutes(total_mins: int) -> str:
    total_mins = max(0, min(total_mins, 23 * 60 + 45))
    return f"{total_mins // 60:02d}:{total_mins % 60:02d}"


def build_itinerary(
    *,
    variant_type: str,
    start_date: date,
    end_date: date,
    destination: str,
    transport: dict,
    hotel: dict,
    budget_per_person: float,
    pace: str = "moderate",
    travel_style: str = "moderate",
    constraints: dict = None,
    destination_places: list[dict] | None = None,
    preferred_start_time: str = "08:00",
) -> dict:
    # Build a day-by-day itinerary variant given transport, hotel, and preferences
    constraints = constraints or {}
    num_days = (end_date - start_date).days
    dest_key = _normalize_dest_key(destination)

    if destination_places:
        activities = _normalize_catalog_places(destination_places, destination)
    else:
        raw_cat = ACTIVITY_CATALOG.get(dest_key, ACTIVITY_CATALOG["default"])
        activities = _normalize_catalog_places(raw_cat, destination)

    activities_filtered = _filter_activities(activities, travel_style, budget_per_person)
    n_per_day = PACE_SLOTS.get(pace, 3)
    day_start_mins = _parse_start_minutes(preferred_start_time)

    days = []
    total_cost = 0.0
    activity_idx = 0

    for day_num in range(num_days + 1):
        current_date = start_date + timedelta(days=day_num)
        items = []

        if day_num == 0:
            items.append({
                "activityName": f"{transport['trainName'] if 'trainName' in transport else transport['busOperator']} — {_origin_label(transport)} → {destination}",
                "description": f"Journey to {destination}. Duration: {transport.get('duration', 'N/A')}",
                "location": destination,
                "timeSlot": transport.get("departureTime", "07:00"),
                "startTime": transport.get("departureTime", "07:00"),
                "endTime": transport.get("arrivalTime", "14:00"),
                "transitMode": "train" if "trainNumber" in transport else "bus",
                "estimatedCost": _get_transport_fare(transport, travel_style),
                "bookingRef": transport.get("trainNumber") or transport.get("busOperator", ""),
                "apiSource": transport.get("source", "mock"),
                "rawApiData": transport,
            })
            total_cost += _get_transport_fare(transport, travel_style)

            items.append({
                "activityName": f"Hotel Check-in: {hotel['hotelName']}",
                "description": f"Check in at {hotel['hotelName']}. Address: {hotel.get('address', '')}",
                "location": hotel["hotelName"],
                "timeSlot": "15:00",
                "startTime": "15:00",
                "endTime": "16:00",
                "transitMode": None,
                "estimatedCost": hotel["pricePerNight"],
                "bookingRef": hotel["hotelId"],
                "apiSource": hotel.get("source", "booking"),
                "rawApiData": {k: v for k, v in hotel.items() if k != "rawApiData"},
            })
            total_cost += hotel["pricePerNight"]

            if activities_filtered:
                eve = activities_filtered[activity_idx % len(activities_filtered)]
                items.append(_make_activity_item(eve, "17:00", "19:00"))
                total_cost += eve["cost"]
                activity_idx += 1

        elif day_num == num_days:
            morning_start = _fmt_minutes(day_start_mins)
            morning_end_mins = min(day_start_mins + 150, 12 * 60 + 30)
            morning_end = _fmt_minutes(morning_end_mins)
            checkout_start = _fmt_minutes(max(morning_end_mins + 15, 11 * 60))
            checkout_end = _fmt_minutes(max(morning_end_mins + 60, 11 * 60 + 45))

            if activities_filtered:
                morning = activities_filtered[activity_idx % len(activities_filtered)]
                items.append(_make_activity_item(morning, morning_start, morning_end))
                total_cost += morning["cost"]
                activity_idx += 1

            items.append({
                "activityName": f"Hotel Checkout: {hotel['hotelName']}",
                "location": hotel["hotelName"],
                "timeSlot": checkout_start, "startTime": checkout_start, "endTime": checkout_end,
                "transitMode": None, "estimatedCost": 0,
                "apiSource": hotel.get("source"), "rawApiData": None, "bookingRef": hotel["hotelId"],
                "description": "Check out and collect luggage.",
            })

            return_dep = _fmt_minutes(max(morning_end_mins + 120, 14 * 60))
            items.append({
                "activityName": f"Return Journey: {destination} → Home",
                "description": f"Return {transport.get('duration', 'N/A')} journey back home.",
                "location": "Departure Station / Bus Stand",
                "timeSlot": return_dep, "startTime": return_dep, "endTime": None,
                "transitMode": "train" if "trainNumber" in transport else "bus",
                "estimatedCost": _get_transport_fare(transport, travel_style),
                "bookingRef": transport.get("trainNumber") or transport.get("busOperator", ""),
                "apiSource": transport.get("source", "mock"),
                "rawApiData": None,
            })
            total_cost += _get_transport_fare(transport, travel_style)

        else:
            time_slots = _generate_time_slots(n_per_day, preferred_start_time)
            lunch_start_mins = max(day_start_mins + 210, 13 * 60)
            lunch_start = _fmt_minutes(lunch_start_mins)
            lunch_end = _fmt_minutes(lunch_start_mins + 60)

            for slot_start, slot_end in time_slots:
                if activities_filtered:
                    act = activities_filtered[activity_idx % len(activities_filtered)]
                    items.append(_make_activity_item(act, slot_start, slot_end))
                    total_cost += act["cost"]
                    activity_idx += 1

            total_cost += hotel["pricePerNight"]

            items.append({
                "activityName": "Meals (Breakfast + Lunch + Dinner)",
                "description": "Local dining exploring regional cuisine.",
                "location": destination,
                "timeSlot": lunch_start, "startTime": lunch_start, "endTime": lunch_end,
                "transitMode": None, "estimatedCost": 500,
                "bookingRef": None, "apiSource": None, "rawApiData": None,
            })
            total_cost += 500

        days.append({"dayNumber": day_num + 1, "date": current_date.isoformat(), "items": items})

    data_sources = _build_data_sources(transport, hotel)
    merged_constraints = dict(constraints or {})
    merged_constraints["dataSources"] = data_sources
    merged_constraints["preferredStartTime"] = _fmt_minutes(day_start_mins)

    return {
        "variantType": variant_type,
        "summary": _build_summary(variant_type, destination, transport, hotel, num_days, total_cost),
        "totalCostPerPerson": round(total_cost, 2),
        "constraints": merged_constraints,
        "dataSources": data_sources,
        "days": days,
    }


def generate_variants(
    *,
    start_date: date,
    end_date: date,
    destination: str,
    trains: list,
    buses: list,
    hotels: list,
    group_stats: dict,
    member_count: int,
    destination_places: list[dict] | None = None,
    preferred_start_time: str = "08:00",
) -> list[dict]:
    # Generate up to five distinct itinerary variants covering various budgets and styles
    budget_avg  = _extract_budget(group_stats, "avg", 2000)
    budget_min  = _extract_budget(group_stats, "min", 1000)
    budget_max  = _extract_budget(group_stats, "max", 3000)
    pace        = _extract_pace(group_stats)
    style       = _extract_style(group_stats)

    num_days = (end_date - start_date).days

    best_train  = _pick_best_transport(trains, budget_avg)
    night_train = _pick_overnight(trains + buses)
    cheap_train = _pick_cheapest(trains + buses)

    best_hotel    = _pick_hotel(hotels, budget_avg * num_days / max(num_days, 1))
    budget_hotel  = _pick_hotel(hotels, budget_min * num_days / max(num_days, 1))
    premium_hotel = _pick_hotel(hotels, budget_max * num_days / max(num_days, 1), prefer_high=True)

    variants = []

    if best_train and best_hotel:
        variants.append(build_itinerary(
            variant_type="optimal", start_date=start_date, end_date=end_date,
            destination=destination, transport=best_train, hotel=best_hotel,
            budget_per_person=budget_avg, pace=pace, travel_style=style,
            destination_places=destination_places, preferred_start_time=preferred_start_time,
        ))

    if best_train and premium_hotel:
        variants.append(build_itinerary(
            variant_type="budget_flex_20", start_date=start_date, end_date=end_date,
            destination=destination, transport=best_train, hotel=premium_hotel,
            budget_per_person=budget_avg * 1.2, pace=pace, travel_style=style,
            constraints={"budget_increase_pct": 20},
            destination_places=destination_places, preferred_start_time=preferred_start_time,
        ))

    if best_train and best_hotel:
        variants.append(build_itinerary(
            variant_type="duration_extend_2d", start_date=start_date, end_date=end_date + timedelta(days=2),
            destination=destination, transport=best_train, hotel=best_hotel,
            budget_per_person=budget_avg, pace=pace, travel_style=style,
            constraints={"extra_days": 2},
            destination_places=destination_places, preferred_start_time=preferred_start_time,
        ))

    if night_train:
        night_hotel = best_hotel or budget_hotel
        if night_hotel:
            variants.append(build_itinerary(
                variant_type="night_travel", start_date=start_date, end_date=end_date,
                destination=destination, transport=night_train, hotel=night_hotel,
                budget_per_person=budget_avg, pace="fast", travel_style=style,
                constraints={"overnight_journey": True},
                destination_places=destination_places, preferred_start_time=preferred_start_time,
            ))

    if cheap_train and budget_hotel:
        variants.append(build_itinerary(
            variant_type="budget_strict", start_date=start_date, end_date=end_date,
            destination=destination, transport=cheap_train, hotel=budget_hotel,
            budget_per_person=budget_min, pace="slow", travel_style=style,
            constraints={"budget_mode": True},
            destination_places=destination_places, preferred_start_time=preferred_start_time,
        ))

    return variants


def recover_from_mishap(
    *,
    itinerary_items: list[dict],
    missed_item_id: str,
    current_time: datetime,
    next_available_transport: dict | None,
) -> tuple[list[dict], int]:
    # Dynamically shift subsequent scheduled itinerary items upon a missed transport event
    missed_idx = next((i for i, item in enumerate(itinerary_items) if item.get("id") == missed_item_id), -1)
    if missed_idx == -1:
        return itinerary_items, 0

    itinerary_items[missed_idx]["isMissed"] = True

    if not next_available_transport:
        return itinerary_items, 0

    missed_start = _parse_time(itinerary_items[missed_idx].get("startTime", "08:00"), current_time.date())
    next_dep     = _parse_time(next_available_transport.get("departureTime", "12:00"), current_time.date())
    delay_hrs    = max(0, (next_dep - missed_start).total_seconds() / 3600)

    rescheduled_count = 0
    for item in itinerary_items[missed_idx + 1:]:
        if item.get("startTime"):
            orig = _parse_time(item["startTime"], current_time.date())
            new_start = orig + timedelta(hours=delay_hrs)
            item["startTime"] = new_start.strftime("%H:%M")
            if item.get("endTime"):
                orig_end = _parse_time(item["endTime"], current_time.date())
                item["endTime"] = (orig_end + timedelta(hours=delay_hrs)).strftime("%H:%M")
            item["isRescheduled"] = True
            rescheduled_count += 1

    itinerary_items[missed_idx + 1] = {
        **itinerary_items[missed_idx],
        "activityName": f"Alternative Transport: {next_available_transport.get('trainName', next_available_transport.get('busOperator', 'Next Available'))}",
        "startTime": next_available_transport.get("departureTime"),
        "endTime": next_available_transport.get("arrivalTime"),
        "isMissed": False,
        "isRescheduled": True,
        "rawApiData": next_available_transport,
    }

    return itinerary_items, rescheduled_count


def _normalize_dest_key(dest: str) -> str:
    # Normalize destination name string to match catalog keys
    return dest.lower().split(",")[0].split(" ")[0]


def _filter_activities(activities: list, style: str, budget: float) -> list:
    # Filter and prioritize activities matching style/trip_modes and budget constraint
    style_lower = (style or "balanced").lower()
    if "adventur" in style_lower:
        order = ["adventure", "outdoor", "sightseeing", "culture", "leisure", "food", "shopping", "spiritual"]
        target_mode = "adventurous"
    elif "relax" in style_lower or "luxury" in style_lower:
        order = ["leisure", "culture", "sightseeing", "food", "shopping", "spiritual", "outdoor", "adventure"]
        target_mode = "relaxed"
    elif "cultur" in style_lower:
        order = ["culture", "spiritual", "sightseeing", "food", "shopping", "leisure", "outdoor", "adventure"]
        target_mode = "cultural"
    else:
        order = ["sightseeing", "culture", "outdoor", "food", "leisure", "adventure", "spiritual", "shopping"]
        target_mode = "balanced"

    def _sort_key(a: dict) -> tuple[int, int]:
        modes = a.get("trip_modes") or []
        mode_match = 0 if (target_mode in modes or "balanced" in modes) else 1
        cat_rank = order.index(a["category"]) if a["category"] in order else 99
        return (mode_match, cat_rank)

    sorted_acts = sorted(activities, key=_sort_key)
    affordable = [a for a in sorted_acts if a["cost"] <= max(budget * 0.45, 500)]
    return affordable if affordable else sorted_acts


def _generate_time_slots(n: int, preferred_start_time: str = "08:00") -> list[tuple[str, str]]:
    # Dynamically generate activity start and end time windows starting from the group's chosen start time
    start_mins = _parse_start_minutes(preferred_start_time)
    n = max(1, min(n, 4))

    slot_duration = {1: 240, 2: 180, 3: 150, 4: 120}[n]
    gap = 45 if n >= 3 else 60
    slots: list[tuple[str, str]] = []
    cur = start_mins

    for idx in range(n):
        end = cur + slot_duration
        slots.append((_fmt_minutes(cur), _fmt_minutes(end)))
        # Add slightly longer midday lunch break after the first/second morning slot
        next_gap = 75 if (idx == 0 and n >= 2 and end >= 12 * 60) else gap
        cur = end + next_gap
    return slots


def _make_activity_item(act: dict, start: str, end: str) -> dict:
    # Create a standardized itinerary activity dictionary
    return {
        "activityName": act["name"],
        "description": act.get("description") or f"{act['category'].capitalize()} activity.",
        "location": act.get("location"),
        "timeSlot": start,
        "startTime": start,
        "endTime": end,
        "transitMode": None,
        "estimatedCost": act["cost"],
        "bookingRef": None,
        "apiSource": "vectordb",
        "rawApiData": None,
    }


def _get_transport_fare(transport: dict, style: str) -> float:
    # Determine estimated ticket fare based on travel style tier
    if "trainNumber" in transport:
        if style == "luxury":
            return transport.get("faresSecondAC", 1400)
        elif style == "adventure" or style == "moderate":
            return transport.get("faresThirdAC", 900)
        else:
            return transport.get("faresSleeper", 600)
    return transport.get("fare", 700)


def _origin_label(transport: dict) -> str:
    # Extract origin station or label from transport payload
    return transport.get("fromStation", "Origin")


def _pick_best_transport(transports: list, budget: float) -> dict | None:
    # Select highest-value transport option within comfortable budget percentage
    if not transports:
        return None
    affordable = [t for t in transports if _get_transport_fare(t, "moderate") <= budget * 0.4]
    return affordable[0] if affordable else transports[0]


def _pick_overnight(transports: list) -> dict | None:
    # Find transport option departing during night hours
    for t in transports:
        dep_hr = _parse_hour(t.get("departureTime", ""))
        if dep_hr >= 18 or dep_hr <= 4:
            return t
    return transports[-1] if transports else None


def _pick_cheapest(transports: list) -> dict | None:
    # Select the lowest cost transport option
    if not transports:
        return None
    return min(transports, key=lambda t: _get_transport_fare(t, "slow"))


def _pick_hotel(hotels: list, budget: float, prefer_high: bool = False) -> dict | None:
    # Select hotel optimizing for guest review rating within budget
    if not hotels:
        return None
    fits = [h for h in hotels if h["pricePerNight"] <= budget]
    if not fits:
        fits = hotels
    return max(fits, key=lambda h: h["rating"]) if prefer_high else max(fits, key=lambda h: h["rating"] / max(h["pricePerNight"], 1))


def _extract_budget(group_stats: dict, key: str, default: float) -> float:
    # Extract a numeric budget value from group stats dictionary
    try:
        return float(group_stats.get("budget", {}).get(f"group_{key}", default))
    except (TypeError, ValueError):
        return default


def _extract_pace(group_stats: dict) -> str:
    # Extract majority pace preference from group stats dictionary
    try:
        return group_stats.get("pace", {}).get("majority_pace", "moderate")
    except Exception:
        return "moderate"


def _extract_style(group_stats: dict) -> str:
    # Extract majority travel style from group stats dictionary
    try:
        return group_stats.get("travel_styles", {}).get("majority_style", "moderate")
    except Exception:
        return "moderate"


def _build_summary(variant_type: str, dest: str, transport: dict, hotel: dict, days: int, cost: float) -> str:
    # Generate human-readable summary text describing the itinerary variant
    labels = {
        "optimal":            f"Best-fit itinerary — {days} days in {dest}",
        "budget_flex_20":     f"Upgraded comfort (+20% budget) — {days} days in {dest}",
        "duration_extend_2d": f"Extended trip (+2 days) — {days + 2} days in {dest}",
        "night_travel":       f"Overnight travel variant — {days} days in {dest}, more daytime exploration",
        "budget_strict":      f"Budget-optimized — {days} days in {dest}, under tightest constraints",
        "mishap_recovery":    f"Recovery itinerary after schedule change",
    }
    base = labels.get(variant_type, f"{variant_type} — {days} days")
    t_name = transport.get("trainName") or transport.get("busOperator", "Transport")
    h_name = hotel.get("hotelName", "Hotel")
    return f"{base}. Transport: {t_name}. Stay: {h_name}. Est. cost/person: ₹{cost:,.0f}."


def _parse_time(time_str: str, ref_date: date) -> datetime:
    # Parse time string and combine with reference date into datetime object
    try:
        hm = time_str.strip()[:5]
        t = datetime.strptime(hm, "%H:%M")
        return datetime.combine(ref_date, t.time())
    except Exception:
        return datetime.combine(ref_date, datetime.min.time().replace(hour=9))


def _parse_hour(time_str: str) -> int:
    # Extract hour integer from time string
    try:
        return int(time_str.split(":")[0])
    except Exception:
        return 9
