import os
import httpx

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "310a22e009msh27b357835fe98edp179b08jsn6eed694c1863")

TRAIN_HOST = "indian-railway-irctc.p.rapidapi.com"
HOTEL_HOST = "booking-com15.p.rapidapi.com"

RAPIDAPI_HEADERS = {
    "Content-Type": "application/json",
    "x-rapidapi-key": RAPIDAPI_KEY,
}

# Common Indian city -> primary IRCTC station code mapping for instant resolution
_CITY_TO_STATION_CODE = {
    "delhi": "NDLS", "new delhi": "NDLS", "mumbai": "CSMT", "bombay": "CSMT",
    "bengaluru": "SBC", "bangalore": "SBC", "chennai": "MAS", "madras": "MAS",
    "kolkata": "HWH", "calcutta": "HWH", "hyderabad": "SC", "pune": "PUNE",
    "ahmedabad": "ADI", "jaipur": "JP", "udaipur": "UDZ", "jodhpur": "JU",
    "jaisalmer": "JSM", "bikaner": "BKN", "ajmer": "AII", "pushkar": "AII",
    "kota": "KOTA", "agra": "AGC", "varanasi": "BSB", "banaras": "BSB",
    "lucknow": "LKO", "prayagraj": "PRYJ", "allahabad": "PRYJ", "ayodhya": "AY",
    "mathura": "MTJ", "kanpur": "CNB", "gorakhpur": "GKP", "jhansi": "VGLJ",
    "amritsar": "ASR", "chandigarh": "CDG", "ludhiana": "LDH", "jalandhar": "JUC",
    "jammu": "JAT", "katra": "SVDK", "pathankot": "PTK", "haridwar": "HW",
    "rishikesh": "RKSH", "dehradun": "DDN", "kathgodam": "KGM", "nainital": "KGM",
    "shimla": "KLK", "manali": "CDG", "dharamshala": "PTKC", "goa": "MAO",
    "panaji": "MAO", "madgaon": "MAO", "kochi": "ERS", "ernakulam": "ERS",
    "alleppey": "ALLP", "alappuzha": "ALLP", "thiruvananthapuram": "TVC",
    "trivandrum": "TVC", "kozhikode": "CLT", "calicut": "CLT", "thrissur": "TCR",
    "coimbatore": "CBE", "madurai": "MDU", "rameswaram": "RMM", "kanyakumari": "CAPE",
    "tiruchirappalli": "TPJ", "trichy": "TPJ", "thanjavur": "TJ", "mysuru": "MYS",
    "mysore": "MYS", "mangaluru": "MAQ", "mangalore": "MAQ", "udupi": "UD",
    "gokarna": "GOK", "hampi": "HPT", "hospet": "HPT", "visakhapatnam": "VSKP",
    "vizag": "VSKP", "vijayawada": "BZA", "tirupati": "TPTY", "bhubaneswar": "BBS",
    "puri": "PURI", "cuttack": "CTC", "patna": "PNBE", "gaya": "GAYA",
    "bodh gaya": "GAYA", "ranchi": "RNC", "jamshedpur": "TATA", "dhanbad": "DHN",
    "bhopal": "BPL", "indore": "INDB", "ujjain": "UJN", "gwalior": "GWL",
    "jabalpur": "JBP", "nagpur": "NGP", "nashik": "NK", "aurangabad": "AWB",
    "kolhapur": "KOP", "shirdi": "SNSI", "surat": "ST", "vadodara": "BRC",
    "rajkot": "RJT", "dwarka": "DWK", "somnath": "SMNH", "bhavnagar": "BVC",
    "bhuj": "BHUJ", "kutch": "BHUJ", "guwahati": "GHY", "siliguri": "NJP",
    "darjeeling": "NJP", "gangtok": "NJP", "raipur": "R", "bilaspur": "BSP",
}


async def _resolve_station_code(city_or_code: str) -> str:
    raw = (city_or_code or "").strip()
    if not raw:
        return ""
    if raw.isupper() and 2 <= len(raw) <= 5 and " " not in raw:
        return raw

    key = raw.lower().split(",")[0].strip()
    if key in _CITY_TO_STATION_CODE:
        return _CITY_TO_STATION_CODE[key]

    # Try RapidAPI IRCTC station search fallback
    try:
        url = f"https://{TRAIN_HOST}/api/v1/searchStation"
        headers = {**RAPIDAPI_HEADERS, "x-rapidapi-host": TRAIN_HOST}
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(url, headers=headers, params={"query": key})
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if isinstance(items, list) and items:
                    code = items[0].get("code") or items[0].get("stationCode")
                    if code:
                        return str(code).upper()
    except Exception:
        pass

    return raw[:4].upper()


async def _resolve_booking_destination(destination: str) -> tuple[str, str]:
    """Resolve city name to Booking.com (dest_id, search_type)."""
    clean = (destination or "").strip().split(",")[0].strip()
    if not clean:
        return destination, "city"
    try:
        url = f"https://{HOTEL_HOST}/api/v1/hotels/searchDestination"
        headers = {**RAPIDAPI_HEADERS, "x-rapidapi-host": HOTEL_HOST}
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(url, headers=headers, params={"query": clean})
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if isinstance(items, list) and items:
                    dest_id = items[0].get("dest_id")
                    search_type = items[0].get("search_type", "city")
                    if dest_id:
                        return str(dest_id), str(search_type)
    except Exception as exc:
        print(f"[TravelAPI] Booking dest lookup failed for '{clean}': {exc}")
    return clean, "city"


async def fetch_trains(origin_code: str, destination_code: str, departure_date: str) -> list[dict]:
    # Fetch available trains between stations via RailwayAPI IRCTC integration
    from_code = await _resolve_station_code(origin_code)
    to_code = await _resolve_station_code(destination_code)

    url = f"https://{TRAIN_HOST}/api/trains/v1/train/betweenStations"
    params = {
        "trainNo": "",
        "fromStation": from_code,
        "toStation": to_code,
        "date": departure_date,
        "isH5": "true",
        "client": "web",
    }
    headers = {**RAPIDAPI_HEADERS, "x-rapidapi-host": TRAIN_HOST, "x-rapid-api": "rapid-api-database"}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            trains = data.get("data", {}).get("trainList", [])
            return _normalize_trains(trains, departure_date, origin_code, destination_code)
    except Exception as e:
        print(f"[TravelAPI] Train fetch failed ({e}), using mock data.")
        return _mock_trains(origin_code, destination_code, departure_date)


def _normalize_trains(
    raw_trains: list,
    departure_date: str,
    origin_code: str = "",
    destination_code: str = "",
) -> list[dict]:
    # Format and normalize raw API train response records
    result = []
    for t in raw_trains[:10]:
        try:
            result.append({
                "trainNumber": t.get("trainNumber", ""),
                "trainName": t.get("trainName", "Unknown Train"),
                "fromStation": t.get("fromStnCode", origin_code or "Origin"),
                "toStation": t.get("toStnCode", destination_code or "Destination"),
                "departureTime": t.get("departureTime", "06:00"),
                "arrivalTime": t.get("arrivalTime", "14:00"),
                "duration": t.get("duration", "8h 00m"),
                "faresSleeper": _safe_float(t.get("fare", {}).get("sleeper", 500)),
                "faresThirdAC": _safe_float(t.get("fare", {}).get("3A", 900)),
                "faresSecondAC": _safe_float(t.get("fare", {}).get("2A", 1400)),
                "availableSeats": t.get("availableSeats", 20),
                "departureDate": departure_date,
                "source": "railwayapi",
            })
        except Exception:
            continue
    return result if result else _mock_trains(origin_code, destination_code, departure_date)


def _mock_trains(origin: str, destination: str, departure_date: str) -> list[dict]:
    # Generate destination-aware simulated fallback train options
    dest_name = (destination or "Destination").strip().split(",")[0].strip()
    orig_name = (origin or "Origin").strip().split(",")[0].strip()
    dest_lower = dest_name.lower()

    if any(k in dest_lower for k in ("manali", "himachal", "shimla", "kullu")):
        overnight_name = "Himachal Express"
        express_name = "Kalka Shatabdi Express"
    elif any(k in dest_lower for k in ("goa", "kochi", "mangaluru", "udupi", "tarkarli")):
        overnight_name = "Konkan Kanya Express"
        express_name = "Mandovi Superfast Express"
    elif any(k in dest_lower for k in ("jaipur", "udaipur", "jodhpur", "jaisalmer")):
        overnight_name = "Chetak Overnight Express"
        express_name = "Pink City Shatabdi"
    else:
        overnight_name = f"{dest_name} Overnight Express"
        express_name = f"{dest_name} Shatabdi Express"

    return [
        {
            "trainNumber": "12051", "trainName": express_name,
            "fromStation": orig_name, "toStation": dest_name,
            "departureTime": "07:20", "arrivalTime": "13:45",
            "duration": "6h 25m",
            "faresSleeper": 650, "faresThirdAC": 1100, "faresSecondAC": 1550,
            "availableSeats": 30, "departureDate": departure_date, "source": "mock",
        },
        {
            "trainNumber": "14553", "trainName": overnight_name,
            "fromStation": orig_name, "toStation": dest_name,
            "departureTime": "20:00", "arrivalTime": "06:00",
            "duration": "10h 00m",
            "faresSleeper": 450, "faresThirdAC": 900, "faresSecondAC": 1300,
            "availableSeats": 45, "departureDate": departure_date, "source": "mock",
        },
        {
            "trainNumber": "22687", "trainName": f"{orig_name}-{dest_name} Rajdhani",
            "fromStation": orig_name, "toStation": dest_name,
            "departureTime": "16:35", "arrivalTime": "22:55",
            "duration": "6h 20m",
            "faresSleeper": 800, "faresThirdAC": 1350, "faresSecondAC": 1900,
            "availableSeats": 15, "departureDate": departure_date, "source": "mock",
        },
    ]


async def fetch_hotels(
    destination: str,
    checkin_date: str,
    checkout_date: str,
    guests: int,
    max_price_per_night: float,
) -> list[dict]:
    # Resolve city name to Booking.com dest_id first
    dest_id, search_type = await _resolve_booking_destination(destination)

    url = f"https://{HOTEL_HOST}/api/v1/hotels/searchHotels"
    params = {
        "dest_id": dest_id,
        "search_type": search_type,
        "arrival_date": checkin_date,
        "departure_date": checkout_date,
        "adults": str(guests),
        "room_qty": "1",
        "page_number": "1",
        "units": "metric",
        "temperature_unit": "c",
        "languagecode": "en-us",
        "currency_code": "INR",
    }
    headers = {**RAPIDAPI_HEADERS, "x-rapidapi-host": HOTEL_HOST}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            hotels = data.get("data", {}).get("hotels", [])
            return _normalize_hotels(hotels, max_price_per_night, checkin_date, checkout_date, destination)
    except Exception as e:
        print(f"[TravelAPI] Hotel fetch failed ({e}), using mock data.")
        return _mock_hotels(destination, checkin_date, checkout_date, max_price_per_night)


def _normalize_hotels(
    raw_hotels: list,
    max_price: float,
    checkin: str,
    checkout: str,
    destination: str = "",
) -> list[dict]:
    # Clean and filter hotel results to respect nightly pricing constraints
    result = []
    for h in raw_hotels[:15]:
        try:
            prop = h.get("property", {})
            price = _safe_float(
                h.get("priceBreakdown", {}).get("grossPrice", {}).get("value")
                or prop.get("priceBreakdown", {}).get("grossPrice", {}).get("value")
                or 2000
            )
            if price > max_price * 1.35:
                continue
            result.append({
                "hotelId": str(h.get("hotel_id") or h.get("hotelId") or ""),
                "hotelName": prop.get("name") or h.get("name") or "Hotel",
                "pricePerNight": price,
                "rating": _safe_float(prop.get("reviewScore") or h.get("reviewScore") or 7.5),
                "address": prop.get("wishlistName") or h.get("address") or destination,
                "checkin": checkin,
                "checkout": checkout,
                "imageUrl": (prop.get("photoUrls") or h.get("photoUrls") or [""])[0],
                "source": "booking",
            })
        except Exception:
            continue
    return sorted(result, key=lambda x: -x["rating"]) if result else _mock_hotels(destination, checkin, checkout, max_price)


def _mock_hotels(destination: str, checkin: str, checkout: str, max_price: float) -> list[dict]:
    budget_cap = max_price or 2000
    dest_name = (destination or "").strip().split(",")[0].strip() or "Destination"
    dest_lower = dest_name.lower()

    if any(k in dest_lower for k in ("manali", "himachal", "shimla", "kullu")):
        return [
            {"hotelId": "H001", "hotelName": "Snow Valley Resorts",
             "pricePerNight": min(1800, budget_cap), "rating": 8.2,
             "address": "Mall Road, Manali", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H002", "hotelName": "Beas Riverside Camp",
             "pricePerNight": min(900, budget_cap), "rating": 7.5,
             "address": "Old Manali", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H003", "hotelName": "The Himalayan Hotel",
             "pricePerNight": min(2400, budget_cap * 1.2), "rating": 8.7,
             "address": "Circuit House Road, Manali", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H004", "hotelName": "Mountain Hostel Manali",
             "pricePerNight": min(400, budget_cap * 0.4), "rating": 7.0,
             "address": "Old Manali Road", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
        ]

    coastal_keywords = ("andaman", "goa", "kerala", "kovalam", "varkala", "pondicherry", "gokarna", "lakshadweep", "bali", "phuket", "maldives")
    if any(k in dest_lower for k in coastal_keywords):
        return [
            {"hotelId": "H001", "hotelName": f"{dest_name} Bay Resort",
             "pricePerNight": min(1800, budget_cap), "rating": 8.2,
             "address": f"Beachfront Road, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H002", "hotelName": f"{dest_name} Coral Cove Retreat",
             "pricePerNight": min(900, budget_cap), "rating": 7.5,
             "address": f"Coastal Promenade, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H003", "hotelName": f"The {dest_name} Oceanfront Hotel",
             "pricePerNight": min(2400, budget_cap * 1.2), "rating": 8.7,
             "address": f"Harbor View Avenue, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
            {"hotelId": "H004", "hotelName": f"{dest_name} Island Hostel",
             "pricePerNight": min(400, budget_cap * 0.4), "rating": 7.0,
             "address": f"Central Market, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
        ]

    return [
        {"hotelId": "H001", "hotelName": f"{dest_name} Heritage Resort",
         "pricePerNight": min(1800, budget_cap), "rating": 8.2,
         "address": f"Central Avenue, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
        {"hotelId": "H002", "hotelName": f"{dest_name} Boutique Inn",
         "pricePerNight": min(900, budget_cap), "rating": 7.5,
         "address": f"Old Town, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
        {"hotelId": "H003", "hotelName": f"The {dest_name} Grand Hotel",
         "pricePerNight": min(2400, budget_cap * 1.2), "rating": 8.7,
         "address": f"City Center, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
        {"hotelId": "H004", "hotelName": f"{dest_name} Backpackers Hostel",
         "pricePerNight": min(400, budget_cap * 0.4), "rating": 7.0,
         "address": f"Station Road, {dest_name}", "checkin": checkin, "checkout": checkout, "imageUrl": "", "source": "mock"},
    ]


async def fetch_buses(origin: str, destination: str, departure_date: str) -> list[dict]:
    # Destination-aware simulated bus travel options
    dest_name = (destination or "").strip().split(",")[0].strip() or "City"
    orig_name = (origin or "Origin").strip().split(",")[0].strip()
    dest_lower = dest_name.lower()
    is_himachal = any(k in dest_lower for k in ("manali", "himachal", "shimla", "kullu"))
    return [
        {"busOperator": "HRTC Volvo" if is_himachal else f"{dest_name} Express Volvo",
         "busType": "Volvo AC Semi-Sleeper",
         "fromStation": orig_name, "toStation": dest_name,
         "departureTime": "18:00", "arrivalTime": "06:00", "duration": "12h 00m",
         "fare": 900, "availableSeats": 20, "departureDate": departure_date, "source": "mock"},
        {"busOperator": "Manali Travels" if is_himachal else f"{dest_name} Intercity Travels",
         "busType": "Non-AC Sleeper",
         "fromStation": orig_name, "toStation": dest_name,
         "departureTime": "21:00", "arrivalTime": "08:30", "duration": "11h 30m",
         "fare": 550, "availableSeats": 35, "departureDate": departure_date, "source": "mock"},
    ]


def _safe_float(val, default=0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default
