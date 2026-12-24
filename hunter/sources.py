import requests
from urllib.parse import quote

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
USER_AGENT = "OldWebsiteHunter/1.0 (+https://github.com/murtaza44054/old-website-hunter)"

CATEGORY_TAGS = {
    "Plumber": ['["craft"="plumber"]'],
    "Roofing contractor": ['["craft"="roofer"]'],
    "Electrician": ['["craft"="electrician"]'],
    "Builder / construction": ['["craft"="builder"]', '["office"="construction_company"]'],
    "Landscaping": ['["craft"="landscaper"]'],
    "Cleaning service": ['["craft"="cleaning"]'],
    "Auto repair": ['["shop"="car_repair"]'],
    "Restaurant": ['["amenity"="restaurant"]'],
    "Dentist": ['["amenity"="dentist"]'],
    "Hair salon": ['["shop"="hairdresser"]'],
    "Hotel": ['["tourism"="hotel"]'],
    "General local business": ['["website"]'],
}

def _geocode(place, country):
    query = f"{place}, {country}"
    r = requests.get("https://nominatim.openstreetmap.org/search",
                     params={"q": query, "format": "jsonv2", "limit": 1},
                     headers={"User-Agent": USER_AGENT},
                     timeout=25)
    r.raise_for_status()
    data = r.json()
    if not data:
        raise ValueError(f"Could not find location: {query}")
    return float(data[0]["lat"]), float(data[0]["lon"])

def find_businesses(country, city, category, limit=30):
    lat, lon = _geocode(city, country)
    clauses = CATEGORY_TAGS.get(category, CATEGORY_TAGS["General local business"])
    radius = 12000
    selectors = []
    for clause in clauses:
        selectors.extend([
            f'node(around:{radius},{lat},{lon}){clause};',
            f'way(around:{radius},{lat},{lon}){clause};',
            f'relation(around:{radius},{lat},{lon}){clause};',
        ])
    query = "[out:json][timeout:45];(" + "".join(selectors) + ");out center tags;"
    last_error = None
    data = None
    for endpoint in OVERPASS_URLS:
        try:
            resp = requests.post(endpoint, data={"data": query},
                                 headers={"User-Agent": USER_AGENT},
                                 timeout=60)
            resp.raise_for_status()
            data = resp.json()
            break
        except Exception as exc:
            last_error = exc
    if data is None:
        raise RuntimeError(f"OpenStreetMap query unavailable: {last_error}")
    results, seen = [], set()
    for item in data.get("elements", []):
        tags = item.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        website = tags.get("website") or tags.get("contact:website") or ""
        if website and not website.startswith(("http://", "https://")):
            website = "https://" + website
        key = (name.lower(), website.lower())
        if key in seen:
            continue
        seen.add(key)
        center = item.get("center", {})
        item_lat = item.get("lat", center.get("lat"))
        item_lon = item.get("lon", center.get("lon"))
        address = ", ".join(x for x in [
            tags.get("addr:housenumber"), tags.get("addr:street"),
            tags.get("addr:city") or tags.get("addr:suburb"),
            tags.get("addr:postcode"), country
        ] if x)
        results.append({
            "business_name": name,
            "city": tags.get("addr:city") or tags.get("addr:suburb") or city,
            "category": category,
            "website": website,
            "emails": tags.get("email") or tags.get("contact:email") or "",
            "phone": tags.get("phone") or tags.get("contact:phone") or "",
            "address": address,
            "latitude": item_lat,
            "longitude": item_lon,
            "osm_type": item.get("type"),
            "osm_id": item.get("id"),
            "country": country,
        })
        if len(results) >= limit:
            break
    return results
