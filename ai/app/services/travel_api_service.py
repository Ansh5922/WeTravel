import os
import httpx

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "310a22e009msh27b357835fe98edp179b08jsn6eed694c1863")

TRAIN_HOST  = "indian-railway-irctc.p.rapidapi.com"
HOTEL_HOST  = "booking-com15.p.rapidapi.com"

RAPIDAPI_HEADERS = {
    "Content-Type": "application/json",
    "x-rapidapi-key": RAPIDAPI_KEY,
}


async def fetch_trains(origin_code: str, destination_code: str, departure_date: str) -> list[dict]:
    # Fetch available trains between stations via RailwayAPI IRCTC integration
    url = f"https://{TRAIN_HOST}/api/trains/v1/train/betweenStations"
    params = {
        "trainNo": "",
        "fromStation": origin_code,
        "toStation": destination_code,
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


def _normalize_trains(raw_trains: list, departure_date: str, origin_code: str = "", destination_code: str = "") -> list[dict]:
    # Format and normalize raw API train response records
    result = []
    for t in raw_trains[:10]:
        try:
            result.append({
                "trainNumber":    t.get("trainNumber", ""),
                "trainName":      t.get("trainName", "Unknown Train"),
                "departureTime":  t.get("departureTime", "06:00"),
                "arrivalTime":    t.get("arrivalTime", "14:00"),
                "duration":       t.get("duration", "8h 00m"),
                "faresSleeper":   _safe_float(t.get("fare", {}).get("sleeper", 500)),
                "faresThirdAC":   _safe_float(t.get("fare", {}).get("3A", 900)),
                "faresSecondAC":  _safe_float(t.get("fare", {}).get("2A", 1400)),
                "availableSeats": t.get("availableSeats", 20),
                "departureDate":  departure_date,
                "source":         "railwayapi",
            })
        except Exception:
            continue
    return result if result else _mock_trains(origin_code, destination_code, departure_date)


def _mock_trains(origin: str, destination: str, departure_date: str) -> list[dict]:
    # Generate simulated fallback train options for testing and offline resilience
    dest_lower = (destination or "").lower()
    overnight_name = (
        "Himachal Express"
        if any(k in dest_lower for k in ("manali", "himachal", "shimla", "kullu"))
        else "Intercity Overnight Express"
    )
    return [
        {
            "trainNumber": "12051", "trainName": "Shatabdi Express",
            "departureTime": "07:20", "arrivalTime": "13:45",
            "duration": "6h 25m",
            "faresSleeper": 650, "faresThirdAC": 1100, "faresSecondAC": 1550,
            "availableSeats": 30, "departureDate": departure_date, "source": "mock",
        },
        {
            "trainNumber": "14553", "trainName": overnight_name,
            "departureTime": "20:00", "arrivalTime": "06:00",
            "duration": "10h 00m",
            "faresSleeper": 450, "faresThirdAC": 900, "faresSecondAC": 1300,
            "availableSeats": 45, "departureDate": departure_date, "source": "mock",
        },
        {
            "trainNumber": "22687", "trainName": "Delhi Rajdhani",
            "departureTime": "16:35", "arrivalTime": "22:55",
            "duration": "6h 20m",
            "faresSleeper": 800, "faresThirdAC": 1350, "faresSecondAC": 1900,
            "availableSeats": 15, "departureDate": departure_date, "source": "mock",
        },
    ]


async def fetch_hotels(destination: str, checkin_date: str, checkout_date: str, guests: int, max_price_per_night: float) -> list[dict]:
    # Query live hotel accommodations via Booking.com RapidAPI endpoint
    url = f"https://{HOTEL_HOST}/api/v1/hotels/searchHotels"
    params = {
        "dest_id": destination,
        "search_type": "city",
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


def _normalize_hotels(raw_hotels: list, max_price: float, checkin: str, checkout: str, destination: str = "") -> list[dict]:
    # Clean and filter hotel results to respect nightly pricing constraints
    result = []
    for h in raw_hotels[:15]:
        try:
            price = _safe_float(h.get("priceBreakdown", {}).get("grossPrice", {}).get("value", 2000))
            if price > max_price * 1.2:
                continue
            result.append({
                "hotelId":        str(h.get("hotelId", "")),
                "hotelName":      h.get("name", "Hotel"),
                "pricePerNight":  price,
                "rating":         _safe_float(h.get("reviewScore", 7.0)),
                "address":        h.get("address", ""),
                "checkin":        checkin,
                "checkout":       checkout,
                "imageUrl":       (h.get("photoUrls") or [""])[0],
                "source":         "booking",
            })
        except Exception:
            continue
    return sorted(result, key=lambda x: -x["rating"]) if result else _mock_hotels(destination, checkin, checkout, max_price)


def _mock_hotels(destination: str, checkin: str, checkout: str, max_price: float) -> list[dict]:
    # Generate destination-appropriate simulated accommodations when external API fails
    budget_cap = max_price or 2000
    dest_name = (destination or "").strip() or "Destination"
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
    # Fetch bus travel options connecting origin and destination
    return _mock_buses(origin, destination, departure_date)


def _mock_buses(origin: str, destination: str, departure_date: str) -> list[dict]:
    # Generate simulated bus travel options
    dest_name = (destination or "").strip() or "City"
    dest_lower = dest_name.lower()
    is_himachal = any(k in dest_lower for k in ("manali", "himachal", "shimla", "kullu"))
    return [
        {"busOperator": "HRTC Volvo" if is_himachal else "State Express Volvo", "busType": "Volvo AC Semi-Sleeper",
         "departureTime": "18:00", "arrivalTime": "06:00", "duration": "12h 00m",
         "fare": 900, "availableSeats": 20, "departureDate": departure_date, "source": "mock"},
        {"busOperator": "Manali Travels" if is_himachal else f"{dest_name} Intercity Travels", "busType": "Non-AC Sleeper",
         "departureTime": "21:00", "arrivalTime": "08:30", "duration": "11h 30m",
         "fare": 550, "availableSeats": 35, "departureDate": departure_date, "source": "mock"},
    ]


def _safe_float(val, default=0.0) -> float:
    # Safely convert value to float with fallback
    try:
        return float(val)
    except (TypeError, ValueError):
        return default
