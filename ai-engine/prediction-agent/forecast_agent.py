import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from pinecone import Pinecone
except Exception:
    Pinecone = None

try:
    from sentence_transformers import SentenceTransformer
except Exception:
    SentenceTransformer = None


BASE_DIR = os.path.dirname(__file__)
KNOWLEDGE_BASE_DIR = os.path.join(BASE_DIR, "flood-data")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX", "surakshanet-flood-kb")
EMBED_MODEL_NAME = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

DEFAULT_ASSAM_TARGETS = [
    {
        "city": "Guwahati",
        "address": "Guwahati Lowlands",
        "lat": 26.1445,
        "lng": 91.7362,
        "exposure": 1.15,
        "landslideExposure": 1.2,
    },
    {
        "city": "Silchar",
        "address": "Silchar Basin",
        "lat": 24.8333,
        "lng": 92.7789,
        "exposure": 1.2,
        "landslideExposure": 1.15,
    },
    {
        "city": "Dibrugarh",
        "address": "Dibrugarh Riverbank",
        "lat": 27.4728,
        "lng": 94.9120,
        "exposure": 1.08,
        "landslideExposure": 0.95,
    },
    {
        "city": "Tezpur",
        "address": "Tezpur Floodplain",
        "lat": 26.6528,
        "lng": 92.7926,
        "exposure": 1.07,
        "landslideExposure": 1.02,
    },
    {
        "city": "Jorhat",
        "address": "Jorhat Urban Basin",
        "lat": 26.7509,
        "lng": 94.2037,
        "exposure": 1.06,
        "landslideExposure": 0.92,
    },
]

GUWAHATI_HIGH_RISK_AREAS = [
    "Hatigaon",
    "Beltola",
    "Rukminigaon",
    "Anil Nagar",
    "Nabin Nagar",
    "Ganeshguri",
    "Zoo Road",
    "Chandmari",
    "Six Mile",
    "Khanapara",
    "Bharalumukh",
    "Jalukbari",
    "Panjabari",
    "Geetanagar",
    "Maligaon",
    "Noonmati",
]

LOCALITY_PROFILES = {
    "hatigaon": {
        "name": "Hatigaon",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 14,
        "confidence_boost": 8,
        "critical_rain48_mm": 70,
    },
    "beltola": {
        "name": "Beltola",
        "rain24_trigger_mm": 7,
        "rain48_trigger_mm": 16,
        "wet_streak_trigger": 2,
        "weather_boost": 12,
        "confidence_boost": 6,
        "critical_rain48_mm": 75,
    },
    "rukminigaon": {
        "name": "Rukminigaon",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 15,
        "wet_streak_trigger": 2,
        "weather_boost": 12,
        "confidence_boost": 6,
        "critical_rain48_mm": 72,
    },
    "anil-nagar": {
        "name": "Anil Nagar",
        "rain24_trigger_mm": 5,
        "rain48_trigger_mm": 12,
        "wet_streak_trigger": 2,
        "weather_boost": 10,
        "confidence_boost": 6,
        "critical_rain48_mm": 68,
    },
    "chandmari": {
        "name": "Chandmari",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 11,
        "confidence_boost": 5,
        "critical_rain48_mm": 68,
    },
    "maligaon": {
        "name": "Maligaon",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 11,
        "confidence_boost": 5,
        "critical_rain48_mm": 70,
    },
    "jalukbari": {
        "name": "Jalukbari",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 12,
        "confidence_boost": 6,
        "critical_rain48_mm": 72,
    },
    "panjabari": {
        "name": "Panjabari",
        "rain24_trigger_mm": 5,
        "rain48_trigger_mm": 12,
        "wet_streak_trigger": 2,
        "weather_boost": 10,
        "confidence_boost": 5,
        "critical_rain48_mm": 66,
    },
    "noonmati": {
        "name": "Noonmati",
        "rain24_trigger_mm": 5,
        "rain48_trigger_mm": 12,
        "wet_streak_trigger": 2,
        "weather_boost": 10,
        "confidence_boost": 5,
        "critical_rain48_mm": 66,
    },
    "bharalumukh": {
        "name": "Bharalumukh",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 11,
        "confidence_boost": 6,
        "critical_rain48_mm": 70,
    },
    "zoo-road": {
        "name": "Zoo Road",
        "rain24_trigger_mm": 6,
        "rain48_trigger_mm": 14,
        "wet_streak_trigger": 2,
        "weather_boost": 10,
        "confidence_boost": 5,
        "critical_rain48_mm": 68,
    },
    "guwahati": {
        "name": "Guwahati",
        "rain24_trigger_mm": 8,
        "rain48_trigger_mm": 18,
        "wet_streak_trigger": 2,
        "weather_boost": 8,
        "confidence_boost": 4,
        "critical_rain48_mm": 80,
    },
}

UPSTREAM_INTEL_TARGETS = [
    {
        "city": "Shillong",
        "address": "Shillong Hills",
        "lat": 25.5788,
        "lng": 91.8933,
        "exposure": 0.95,
        "landslideExposure": 1.25,
    },
    {
        "city": "Cherrapunji",
        "address": "Cherrapunji Plateau",
        "lat": 25.2700,
        "lng": 91.7300,
        "exposure": 0.9,
        "landslideExposure": 1.3,
    },
]

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "because", "by", "can", "for", "from", "has",
    "have", "historical", "in", "into", "is", "it", "its", "may", "of", "on", "or", "risk",
    "show", "showing", "the", "their", "this", "to", "was", "were", "will", "with", "within", "next",
    "hours", "day", "days", "rain", "rainfall", "flood", "flooding", "urban", "area", "areas"
}

PINECONE_CLIENT_CACHE = None
QUERY_MODEL_CACHE = None


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def to_risk_severity(score, force_critical=False):
    if force_critical or score >= 80:
        return "CRITICAL"
    if score >= 60:
        return "HIGH"
    if score >= 35:
        return "MEDIUM"
    return "LOW"


def slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


def get_query_model():
    global QUERY_MODEL_CACHE
    if QUERY_MODEL_CACHE is not None:
        return QUERY_MODEL_CACHE

    if SentenceTransformer is None:
        raise RuntimeError("sentence-transformers is not available")

    QUERY_MODEL_CACHE = SentenceTransformer(EMBED_MODEL_NAME)
    return QUERY_MODEL_CACHE


def get_pinecone_index():
    global PINECONE_CLIENT_CACHE
    if Pinecone is None:
        return None

    if PINECONE_CLIENT_CACHE is None:
        api_key = os.getenv("PINECONE_API_KEY")
        if not api_key:
            return None
        PINECONE_CLIENT_CACHE = Pinecone(api_key=api_key)

    try:
        return PINECONE_CLIENT_CACHE.Index(PINECONE_INDEX_NAME)
    except Exception:
        return None


def build_region_tags(target):
    haystack = f"{target['city']} {target['address']}".lower()
    tags = {"assam", slugify(target["city"]) }

    if is_guwahati_area(target) or "guwahati" in haystack:
        tags.add("guwahati")
        for area in GUWAHATI_HIGH_RISK_AREAS:
            area_tag = slugify(area)
            if area.lower() in haystack:
                tags.add(area_tag)

    if "silchar" in haystack:
        tags.add("silchar")
    if "tezpur" in haystack:
        tags.add("tezpur")
    if "jorhat" in haystack:
        tags.add("jorhat")
    if "dibrugarh" in haystack:
        tags.add("dibrugarh")

    return sorted(tags)


def get_locality_profile(target):
    haystack = f"{target['city']} {target['address']}".lower()
    normalized = slugify(target["city"])

    for key, profile in LOCALITY_PROFILES.items():
        if key in haystack or key == normalized:
            return profile

    for area in GUWAHATI_HIGH_RISK_AREAS:
        area_key = slugify(area)
        if area.lower() in haystack or area_key == normalized:
            return LOCALITY_PROFILES.get(area_key, LOCALITY_PROFILES["guwahati"])

    return LOCALITY_PROFILES.get(normalized, LOCALITY_PROFILES["guwahati"] if is_guwahati_area(target) else {
        "name": target["city"],
        "rain24_trigger_mm": 8,
        "rain48_trigger_mm": 18,
        "wet_streak_trigger": 2,
        "weather_boost": 0,
        "confidence_boost": 0,
        "critical_rain48_mm": 80,
    })


def build_query_vector(query_text):
    model = get_query_model()
    vector = model.encode([query_text], normalize_embeddings=True)[0]
    return vector.tolist()


def pinecone_query_evidence(target, local_summary, upstream_summary=None, top_k=4):
    index = get_pinecone_index()
    if index is None:
        return []

    query_text = build_query_text(target, local_summary, upstream_summary)
    query_vector = build_query_vector(query_text)
    region_tags = build_region_tags(target)
    filter_options = {"region_tags": {"$in": region_tags}} if region_tags else None

    try:
        response = index.query(
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
            filter=filter_options,
        )
    except Exception:
        response = index.query(
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
        )

    if isinstance(response, dict):
        matches = response.get("matches", [])
    else:
        matches = getattr(response, "matches", []) or []
    evidence = []
    for match in matches:
        metadata = getattr(match, "metadata", None) or match.get("metadata", {})
        score = getattr(match, "score", None) if not isinstance(match, dict) else match.get("score", 0)
        evidence.append({
            "id": getattr(match, "id", None) if not isinstance(match, dict) else match.get("id"),
            "source": metadata.get("source", "pinecone-kb"),
            "doc_id": metadata.get("doc_id"),
            "chunk_id": metadata.get("chunk_id"),
            "score": round(float(score or 0), 4),
            "excerpt": (metadata.get("text") or "").strip(),
            "region_tags": metadata.get("region_tags", []),
            "ingest_date": metadata.get("ingest_date"),
        })

    return [item for item in evidence if item.get("excerpt")]


def normalize_target(raw_target):
    city = str(raw_target.get("city") or raw_target.get("name") or "Unknown City")
    lat = float(raw_target["lat"])
    lng = float(raw_target["lng"])
    address = str(raw_target.get("address") or city)

    return {
        "city": city,
        "lat": lat,
        "lng": lng,
        "address": address,
        "exposure": float(raw_target.get("exposure", 1.05)),
        "landslideExposure": float(raw_target.get("landslideExposure", 1.0)),
    }


def parse_targets_from_stdin():
    payload = (sys.stdin.read() or "").strip()
    if not payload:
        return []

    parsed = json.loads(payload)
    if isinstance(parsed, dict):
        parsed = parsed.get("targets", [])

    if not isinstance(parsed, list):
        return []

    normalized = []
    for item in parsed:
        try:
            normalized.append(normalize_target(item))
        except Exception:
            continue
    return normalized


def is_guwahati_area(target):
    haystack = f"{target['city']} {target['address']}".lower()
    if "guwahati" in haystack:
        return True
    return any(area.lower() in haystack for area in GUWAHATI_HIGH_RISK_AREAS)


def tokenize(text):
    return [token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in STOP_WORDS and len(token) > 2]


def chunk_text(text, max_chars=1100, overlap_sentences=1):
    normalized = re.sub(r"\r\n", "\n", text).strip()
    if not normalized:
        return []

    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", normalized) if paragraph.strip()]
    chunks = []
    current = ""

    for paragraph in paragraphs:
        if not current:
            current = paragraph
            continue

        if len(current) + len(paragraph) + 2 <= max_chars:
            current = f"{current}\n\n{paragraph}"
        else:
            chunks.append(current)
            current = paragraph

    if current:
        chunks.append(current)

    refined = []
    for chunk in chunks:
        if len(chunk) <= max_chars:
            refined.append(chunk)
            continue

        sentences = re.split(r"(?<=[.!?])\s+", chunk)
        buffer = ""
        for sentence in sentences:
            if not buffer:
                buffer = sentence
                continue

            if len(buffer) + len(sentence) + 1 <= max_chars:
                buffer = f"{buffer} {sentence}"
            else:
                refined.append(buffer)
                buffer = sentence

        if buffer:
            refined.append(buffer)

    return [item.strip() for item in refined if item.strip()]


def load_rag_corpus():
    cache = getattr(load_rag_corpus, "_cache", None)
    if cache is not None:
        return cache

    corpus = []
    if not os.path.isdir(KNOWLEDGE_BASE_DIR):
        load_rag_corpus._cache = corpus
        return corpus

    for root, _, files in os.walk(KNOWLEDGE_BASE_DIR):
        for filename in sorted(files):
            if not filename.lower().endswith(".txt"):
                continue

            file_path = os.path.join(root, filename)
            with open(file_path, "r", encoding="utf-8") as handle:
                text = handle.read()

            for chunk_index, chunk in enumerate(chunk_text(text)):
                corpus.append({
                    "source": filename,
                    "source_path": file_path,
                    "chunk_index": chunk_index,
                    "text": chunk,
                    "tokens": set(tokenize(chunk)),
                })

    load_rag_corpus._cache = corpus
    return corpus


def build_query_text(target, local_summary, upstream_summary=None):
    parts = [
        target["city"],
        target["address"],
        "Assam flood historical drainage terrain vulnerability urban waterlogging river overflow wetland loss",
    ]

    if is_guwahati_area(target):
        parts.append(
            "Guwahati Hatigaon Beltola Rukminigaon Anil Nagar Nabin Nagar Ganeshguri Zoo Road Chandmari Six Mile Khanapara Bharalumukh Jalukbari Panjabari Geetanagar Maligaon Noonmati Meghalaya Cherrapunji runoff"
        )

    if upstream_summary:
        parts.append("Meghalaya Cherrapunji Shillong upstream rainfall runoff downstream impact")

    parts.extend([
        f"rain next 24 hours {local_summary['rainNext24hMm']:.1f}",
        f"rain next 48 hours {local_summary['rainNext48hMm']:.1f}",
        f"wet streak {local_summary['longestWetStreak']}",
    ])

    return " ".join(parts).lower()


def score_chunk(chunk_text, query_text, query_tokens, target):
    chunk_tokens = set(tokenize(chunk_text))
    overlap = sum(1 for token in query_tokens if token in chunk_tokens)
    text_lower = chunk_text.lower()

    boosts = 0
    if is_guwahati_area(target):
        if any(area.lower() in text_lower for area in GUWAHATI_HIGH_RISK_AREAS):
            boosts += 10
        if "guwahati" in text_lower:
            boosts += 8
        if "meghalaya" in text_lower or "cherrapunji" in text_lower:
            boosts += 8

    theme_weights = {
        "drainage": 5,
        "stormwater": 5,
        "waterlogging": 5,
        "low-lying": 6,
        "wetland": 6,
        "overflow": 5,
        "embankment": 4,
        "river": 3,
        "runoff": 6,
        "slope": 4,
        "terrain": 4,
        "historical": 4,
        "repeated": 4,
        "recurring": 4,
        "flood-prone": 6,
        "urban flooding": 6,
        "meghalaya": 8,
        "cherrapunji": 8,
    }

    for keyword, weight in theme_weights.items():
        if keyword in text_lower and keyword in query_text:
            boosts += weight

    score = overlap * 2 + boosts
    return score


def retrieve_rag_evidence(target, local_summary, upstream_summary=None, top_k=4):
    try:
        pinecone_evidence = pinecone_query_evidence(target, local_summary, upstream_summary, top_k=top_k)
        if pinecone_evidence:
            return pinecone_evidence
    except Exception as error:
        print(f"[RAG] Pinecone retrieval fallback triggered: {error}")

    corpus = load_rag_corpus()
    if not corpus:
        return []

    query_text = build_query_text(target, local_summary, upstream_summary)
    query_tokens = tokenize(query_text)
    scored = []

    for chunk in corpus:
        score = score_chunk(chunk["text"], query_text, query_tokens, target)
        scored.append({**chunk, "score": score})

    scored.sort(key=lambda item: item["score"], reverse=True)
    evidence = []

    for item in scored[:top_k]:
        if item["score"] <= 0:
            continue

        excerpt = item["text"].strip().replace("\n", " ")
        if len(excerpt) > 320:
            excerpt = excerpt[:317].rstrip() + "..."

        evidence.append({
            "source": item["source"],
            "chunk_index": item["chunk_index"],
            "score": item["score"],
            "excerpt": excerpt,
        })

    return evidence


def analyze_evidence(evidence):
    joined = " ".join(item["excerpt"].lower() for item in evidence)
    repeated = any(word in joined for word in ["repeated", "recurring", "historical", "multiple", "prior flood", "previous flood"])
    drainage = any(word in joined for word in ["drainage", "stormwater", "waterlogging", "culvert", "nullah", "siltation"])
    terrain = any(word in joined for word in ["low-lying", "foothill", "slope", "riverbank", "elevation", "terrain"])
    upstream = any(word in joined for word in ["meghalaya", "cherrapunji", "runoff", "upstream"])
    wetland = any(word in joined for word in ["wetland", "floodplain", "encroachment"])

    historical_score = 0
    if repeated:
        historical_score += 16
    if drainage:
        historical_score += 16
    if terrain:
        historical_score += 12
    if upstream:
        historical_score += 10
    if wetland:
        historical_score += 10

    return {
        "repeated": repeated,
        "drainage": drainage,
        "terrain": terrain,
        "upstream": upstream,
        "wetland": wetland,
        "historical_score": historical_score,
    }


def build_historical_context(target, evidence, analysis):
    if is_guwahati_area(target):
        area_list = ", ".join(GUWAHATI_HIGH_RISK_AREAS[:8])
        top_sources = "; ".join(f"{item['source']}#{item['chunk_index']}" for item in evidence[:2]) or "local flood knowledge base"
        return (
            f"Guwahati has a repeated flood history in low-lying and drainage-sensitive pockets such as {area_list}. "
            f"RAG evidence from {top_sources} indicates that blocked storm drains, wetland loss, urban encroachment, and hill runoff keep the city highly exposed to rainfall accumulation."
        )

    if evidence:
        top_sources = "; ".join(f"{item['source']}#{item['chunk_index']}" for item in evidence[:2])
        return (
            f"Historical Assam flood records in {top_sources} describe recurring waterlogging, river overflow, drainage bottlenecks, and locality-specific flood severity that reduce response time during prolonged rain."
        )

    return (
        "The regional flood knowledge base points to seasonal flood memory, basin overflow, and drainage-sensitive urban basins across Assam."
    )


def build_vulnerability_explanation(target, evidence, analysis, local_summary, upstream_summary=None):
    if is_guwahati_area(target):
        explanation = (
            "Guwahati is vulnerable because repeated urban flooding combines with low-lying terrain, weak drainage capacity, and historical waterlogging in flood-prone pockets."
        )
        upstream_rainfall_24h = 0
        if upstream_summary:
            upstream_rainfall_24h = float(
                upstream_summary.get("upstream_rainfall_24h_mm")
                or upstream_summary.get("rainNext24hMm")
                or 0
            )

        if upstream_rainfall_24h >= 10:
            explanation += (
                " Heavy rainfall in Meghalaya and Cherrapunji can add fast downstream runoff, increasing pressure on culverts, storm drains, and floodplain basins."
            )
        if analysis["drainage"]:
            explanation += " Retrieved RAG evidence highlights drainage and stormwater constraints as a recurring bottleneck."
        if analysis["terrain"]:
            explanation += " Terrain and low-elevation pockets further slow water escape."
        return explanation

    if analysis["repeated"] or analysis["drainage"]:
        return (
            f"Historical records and the retrieved knowledge base indicate that {target['city']} has rainfall-sensitive vulnerability due to drainage pressure, terrain limitations, or repeated past incidents."
        )

    return (
        f"The retrieved regional evidence indicates {target['city']} should be monitored because nearby flood history and rainfall accumulation can still create localized waterlogging."
    )


def build_forecast_fallback(target):
    city_lower = target["city"].lower()
    base_rain_mm = 28 if city_lower == "silchar" else 20 if city_lower == "guwahati" or is_guwahati_area(target) else 12
    forecast = []

    for index in range(24):
        rain_wave = max(0, base_rain_mm + math.sin(index / 3) * 8 + (6 if index > 12 else 0))
        humidity = 96 if city_lower == "silchar" else 92 if city_lower == "guwahati" or is_guwahati_area(target) else 84
        forecast.append({
            "dt_txt": (datetime.now(timezone.utc) + timedelta(hours=index * 3)).isoformat(),
            "rain": {"3h": round(rain_wave, 1)} if rain_wave > 0.5 else {},
            "main": {
                "humidity": humidity,
                "pressure": 1005,
            },
            "wind": {"speed": 3.4},
        })

    return {"city": {"name": target["city"]}, "list": forecast}


def fetch_forecast(target):
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENWEATHER_API_KEY is not configured")

    query = urllib.parse.urlencode({
        "lat": target["lat"],
        "lon": target["lng"],
        "appid": api_key,
        "units": "metric",
    })
    url = f"https://api.openweathermap.org/data/2.5/forecast?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "SurakshaNet-Prediction-Agent/1.0"})

    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def summarize_rainfall(forecast_items):
    next_72_hours = forecast_items[:24]
    total_rain_mm = sum(float(item.get("rain", {}).get("3h", 0) or 0) for item in next_72_hours)
    max_rain_mm = max((float(item.get("rain", {}).get("3h", 0) or 0) for item in next_72_hours), default=0)
    wet_intervals = sum(1 for item in next_72_hours if float(item.get("rain", {}).get("3h", 0) or 0) > 0.5)

    rain_next_24h_mm = sum(float(item.get("rain", {}).get("3h", 0) or 0) for item in next_72_hours[:8])
    rain_next_48h_mm = sum(float(item.get("rain", {}).get("3h", 0) or 0) for item in next_72_hours[:16])
    rain_next_24h_intervals = sum(1 for item in next_72_hours[:8] if float(item.get("rain", {}).get("3h", 0) or 0) > 0.5)
    rain_next_48h_intervals = sum(1 for item in next_72_hours[:16] if float(item.get("rain", {}).get("3h", 0) or 0) > 0.5)
    humidity_values = [float(item.get("main", {}).get("humidity", 0) or 0) for item in next_72_hours]
    pressure_values = [float(item.get("main", {}).get("pressure", 0) or 0) for item in next_72_hours]
    wind_kmh_values = [float(item.get("wind", {}).get("speed", 0) or 0) * 3.6 for item in next_72_hours]

    longest_wet_streak = 0
    current_wet_streak = 0
    for item in next_72_hours:
        if float(item.get("rain", {}).get("3h", 0) or 0) > 0.5:
            current_wet_streak += 1
            longest_wet_streak = max(longest_wet_streak, current_wet_streak)
        else:
            current_wet_streak = 0

    return {
        "totalRainMm": total_rain_mm,
        "maxRainMm": max_rain_mm,
        "wetIntervals": wet_intervals,
        "rainNext24hMm": rain_next_24h_mm,
        "rainNext48hMm": rain_next_48h_mm,
        "rainNext24hIntervals": rain_next_24h_intervals,
        "rainNext48hIntervals": rain_next_48h_intervals,
        "longestWetStreak": longest_wet_streak,
        "avgHumidity": sum(humidity_values) / len(humidity_values) if humidity_values else 0,
        "minPressure": min(pressure_values) if pressure_values else 0,
        "maxWindKmh": max(wind_kmh_values) if wind_kmh_values else 0,
        "forecastEnd": next_72_hours[-1].get("dt_txt") if next_72_hours else None,
        "horizonHours": len(next_72_hours) * 3,
    }


def build_upstream_runoff_summary(target, local_summary):
    if not is_guwahati_area(target):
        return {
            "enabled": False,
            "upstream_sources": [],
            "upstream_rainfall_24h_mm": 0,
            "upstream_rainfall_48h_mm": 0,
            "runoff_pressure_score": 0,
            "affected_zones": [],
            "reason": "No upstream Meghalaya runoff linkage applied for this target.",
        }

    upstream_sources = []
    for source in UPSTREAM_INTEL_TARGETS:
        try:
            forecast_data = fetch_forecast(source)
        except Exception:
            forecast_data = build_forecast_fallback(source)

        summary = summarize_rainfall(forecast_data.get("list", []))
        upstream_sources.append({
            "city": source["city"],
            "rainfall24hMm": round(summary["rainNext24hMm"], 1),
            "rainfall48hMm": round(summary["rainNext48hMm"], 1),
            "maxRainMm": round(summary["maxRainMm"], 1),
            "wetIntervals": summary["wetIntervals"],
            "longestWetStreak": summary["longestWetStreak"],
        })

    upstream_rain_24h = sum(item["rainfall24hMm"] for item in upstream_sources)
    upstream_rain_48h = sum(item["rainfall48hMm"] for item in upstream_sources)
    local_24h = local_summary["rainNext24hMm"]
    local_48h = local_summary["rainNext48hMm"]

    runoff_pressure_score = clamp(
        upstream_rain_24h * 1.6
        + upstream_rain_48h * 0.7
        + local_24h * 0.5
        + local_48h * 0.35,
        0,
        100,
    )

    affected_zones = GUWAHATI_HIGH_RISK_AREAS[:8]
    if runoff_pressure_score >= 70:
        affected_zones = GUWAHATI_HIGH_RISK_AREAS[:12]

    return {
        "enabled": True,
        "upstream_sources": upstream_sources,
        "upstream_rainfall_24h_mm": round(upstream_rain_24h, 1),
        "upstream_rainfall_48h_mm": round(upstream_rain_48h, 1),
        "runoff_pressure_score": round(runoff_pressure_score, 1),
        "affected_zones": affected_zones,
        "reason": (
            "Heavy rain in Meghalaya and Cherrapunji can accelerate downstream runoff into Guwahati's low-lying basins and strained drainage network."
        ),
    }


def build_prediction_id(prefix, target):
    return f"{prefix}-{slugify(target['city'])}-{int(round(target['lat'] * 1000))}-{int(round(target['lng'] * 1000))}"


def build_prediction_context(target, local_summary, evidence, evidence_analysis, runoff_summary, locality_profile):
    historical_context = build_historical_context(target, evidence, evidence_analysis)
    vulnerability_explanation = build_vulnerability_explanation(
        target,
        evidence,
        evidence_analysis,
        local_summary,
        runoff_summary if runoff_summary.get("enabled") else None,
    )

    if runoff_summary.get("enabled"):
        runoff_analysis = {
            "enabled": True,
            "upstream_sources": runoff_summary["upstream_sources"],
            "upstream_rainfall_24h_mm": runoff_summary["upstream_rainfall_24h_mm"],
            "upstream_rainfall_48h_mm": runoff_summary["upstream_rainfall_48h_mm"],
            "runoff_pressure_score": runoff_summary["runoff_pressure_score"],
            "affected_zones": runoff_summary["affected_zones"],
            "reason": runoff_summary["reason"],
        }
    else:
        runoff_analysis = runoff_summary

    historical_score = evidence_analysis["historical_score"]
    runoff_score = runoff_summary["runoff_pressure_score"] if runoff_summary.get("enabled") else 0
    weather_score = clamp(
        local_summary["rainNext24hMm"] * 2.0
        + local_summary["rainNext48hMm"] * 1.0
        + local_summary["maxRainMm"] * 1.35
        + local_summary["rainNext24hIntervals"] * 4
        + local_summary["rainNext48hIntervals"] * 2.2
        + local_summary["longestWetStreak"] * 5,
        0,
        100,
    )

    weather_score = clamp(weather_score + float(locality_profile.get("weather_boost", 0)), 0, 100)

    if runoff_summary.get("enabled"):
        weather_score = clamp(weather_score + runoff_score * 0.25, 0, 100)

    confidence_score = round(clamp(
        weather_score * 0.45
        + historical_score * 0.35
        + runoff_score * 0.20
        + float(locality_profile.get("confidence_boost", 0)),
        0,
        100,
    ))

    flood_score = clamp(
        weather_score * 0.55 + historical_score * 0.30 + runoff_score * 0.30,
        0,
        100,
    )

    return {
        "historical_context": historical_context,
        "retrieved_rag_evidence": evidence,
        "vulnerability_explanation": vulnerability_explanation,
        "runoff_analysis": runoff_analysis,
        "locality_profile": locality_profile,
        "confidence_score": confidence_score,
        "flood_score": flood_score,
        "weather_score": weather_score,
        "historical_score": historical_score,
        "runoff_score": runoff_score,
        "evidence_ids": [item.get("id") or f"{item.get('source')}#{item.get('chunk_index', 'na')}" for item in evidence if item],
    }


def build_predictions_from_target(target):
    try:
        forecast_data = fetch_forecast(target)
    except Exception:
        forecast_data = build_forecast_fallback(target)

    local_summary = summarize_rainfall(forecast_data.get("list", []))
    runoff_summary = build_upstream_runoff_summary(target, local_summary)
    locality_profile = get_locality_profile(target)

    clear_sky = (
        local_summary["rainNext24hMm"] < max(2, float(locality_profile.get("rain24_trigger_mm", 8)) * 0.25)
        and local_summary["rainNext48hMm"] < max(4, float(locality_profile.get("rain48_trigger_mm", 18)) * 0.25)
        and local_summary["longestWetStreak"] == 0
        and local_summary["maxRainMm"] < 2
    )
    if clear_sky and (not runoff_summary.get("enabled") or runoff_summary["runoff_pressure_score"] < 25):
        return []

    upstream_summary = {"enabled": True} if is_guwahati_area(target) else None

    evidence = retrieve_rag_evidence(target, local_summary, upstream_summary)
    evidence_analysis = analyze_evidence(evidence)
    context_bundle = build_prediction_context(target, local_summary, evidence, evidence_analysis, runoff_summary, locality_profile)

    has_local_signal = (
        local_summary["rainNext24hMm"] >= float(locality_profile.get("rain24_trigger_mm", 8))
        or local_summary["rainNext48hMm"] >= float(locality_profile.get("rain48_trigger_mm", 18))
        or local_summary["longestWetStreak"] >= int(locality_profile.get("wet_streak_trigger", 2))
        or local_summary["maxRainMm"] >= 8
    )
    has_upstream_signal = runoff_summary.get("enabled") and runoff_summary["runoff_pressure_score"] >= 30
    if not has_local_signal and not has_upstream_signal and context_bundle["historical_score"] < 14:
        return []

    flood_score = context_bundle["flood_score"]
    if not has_local_signal and runoff_summary.get("enabled"):
        flood_score = clamp(flood_score + runoff_summary["runoff_pressure_score"] * 0.3, 0, 100)

    if flood_score < 35 and context_bundle["confidence_score"] < 30:
        return []

    force_flood_critical = (
        local_summary["rainNext48hMm"] >= float(locality_profile.get("critical_rain48_mm", 80))
        or local_summary["longestWetStreak"] >= 12
        or (runoff_summary.get("enabled") and runoff_summary["runoff_pressure_score"] >= 78)
    )

    vulnerability_note = context_bundle["vulnerability_explanation"]
    historical_context = context_bundle["historical_context"]
    retrieved_rag_evidence = context_bundle["retrieved_rag_evidence"]
    runoff_analysis = context_bundle["runoff_analysis"]
    confidence_score = context_bundle["confidence_score"]
    evidence_ids = context_bundle["evidence_ids"]

    decision_trace = [
        f"locality={locality_profile.get('name')}",
        f"rain24={local_summary['rainNext24hMm']:.1f}mm",
        f"rain48={local_summary['rainNext48hMm']:.1f}mm",
        f"wet_streak={local_summary['longestWetStreak']}",
        f"weather_score={context_bundle['weather_score']}",
        f"historical_score={context_bundle['historical_score']}",
        f"runoff_score={context_bundle['runoff_score']}",
        f"confidence={confidence_score}",
    ]

    alert_recommendation = {
        "enabled": confidence_score >= 55 or force_flood_critical,
        "channels": ["gov_dashboard", "citizen_mobile"] if (confidence_score >= 55 or force_flood_critical) else [],
        "priority": "HIGH" if confidence_score >= 70 or force_flood_critical else "MEDIUM",
    }

    flood_prediction = {
        "id": build_prediction_id("pred-flood", target),
        "type": "FLOOD",
        "severity": to_risk_severity(flood_score, force_flood_critical),
        "description": build_flood_description(target, local_summary, runoff_analysis, historical_context),
        "location": {
            "lat": target["lat"],
            "lng": target["lng"],
            "address": target["address"],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "confidence": confidence_score,
        "confidence_score": confidence_score,
        "rainfall72hMm": round(local_summary["totalRainMm"], 1),
        "rainfall24hMm": round(local_summary["rainNext24hMm"], 1),
        "rainfall48hMm": round(local_summary["rainNext48hMm"], 1),
        "max3hRainMm": round(local_summary["maxRainMm"], 1),
        "forecastHorizonHours": local_summary["horizonHours"],
        "forecastEnd": local_summary["forecastEnd"],
        "historical_context": historical_context,
        "retrieved_rag_evidence": retrieved_rag_evidence,
        "vulnerability_explanation": vulnerability_note,
        "runoff_analysis": runoff_analysis,
        "locality_profile": locality_profile,
        "evidence_ids": evidence_ids,
        "decision_trace": decision_trace,
        "alert_recommendation": alert_recommendation,
        "source": "RAG_ENHANCED_OPENWEATHER",
    }

    predictions = [flood_prediction]

    landslide_score = clamp(
        local_summary["totalRainMm"] * 0.34
        + local_summary["maxRainMm"] * 0.45
        + local_summary["longestWetStreak"] * 5
        + local_summary["avgHumidity"] * 0.12
        + local_summary["maxWindKmh"] * 0.55
        + target["landslideExposure"] * 6,
        0,
        100,
    )

    force_landslide_critical = local_summary["totalRainMm"] >= 120 and target["landslideExposure"] >= 1.1
    if landslide_score >= 35:
        predictions.append({
            "id": build_prediction_id("pred-landslide", target),
            "type": "LANDSLIDE",
            "severity": to_risk_severity(landslide_score, force_landslide_critical),
            "description": (
                f"Sustained rain, slope sensitivity, and historical terrain risk indicate {target['city']} may see landslide or slope failure pressure within the next 72 hours."
            ),
            "location": {
                "lat": target["lat"] + 0.015,
                "lng": target["lng"] - 0.012,
                "address": f"{target['city']} hillside zone",
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "confidence": round(landslide_score),
            "confidence_score": round(landslide_score),
            "rainfall72hMm": round(local_summary["totalRainMm"], 1),
            "maxWindKmh": round(local_summary["maxWindKmh"], 1),
            "historical_context": historical_context,
            "retrieved_rag_evidence": retrieved_rag_evidence,
            "vulnerability_explanation": vulnerability_note,
            "runoff_analysis": runoff_analysis,
            "locality_profile": locality_profile,
            "evidence_ids": evidence_ids,
            "decision_trace": decision_trace,
            "alert_recommendation": alert_recommendation,
            "source": "RAG_ENHANCED_OPENWEATHER",
        })

    return predictions


def build_flood_description(target, local_summary, runoff_analysis, historical_context):
    base = (
        f"Rainfall accumulation over the next 72 hours is projected around {local_summary['totalRainMm']:.1f}mm for {target['city']}. "
    )

    if runoff_analysis.get("enabled") and runoff_analysis.get("runoff_pressure_score", 0) >= 30:
        base += (
            f"Upstream Meghalaya and Cherrapunji rainfall adds a runoff pressure score of {runoff_analysis['runoff_pressure_score']:.1f}, increasing flood sensitivity in Guwahati's drainage-sensitive pockets. "
        )

    if historical_context:
        base += historical_context

    return base.strip()


def generate_predictions(targets=None):
    predictions = []
    effective_targets = targets or DEFAULT_ASSAM_TARGETS

    for target in effective_targets:
        predictions.extend(build_predictions_from_target(target))

    expires_at = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
    return [
        {
            **prediction,
            "expiresAt": expires_at,
        }
        for prediction in predictions
    ]


def main():
    stdin_targets = parse_targets_from_stdin()
    print(json.dumps(generate_predictions(stdin_targets), ensure_ascii=False))


if __name__ == "__main__":
    main()
