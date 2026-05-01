"""
API Integration Script - Weather / Crypto / News
Fetches live data using the requests module, parses JSON, and supports search/filter.

Free APIs used (no key required):
  - Weather : open-meteo.com  +  geocoding from open-meteo
  - Crypto  : api.coingecko.com
  - News    : gnews.io (free tier - limited) / saurav.tech (no key demo)
"""

import requests
import json
import logging
import datetime

# ─── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("api_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ─── Helpers ──────────────────────────────────────────────────────────────────

def fetch_json(url: str, params: dict = None) -> dict | None:
    """Make a GET request and return parsed JSON, or None on failure."""
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        logger.info(f"GET {response.url} → {response.status_code}")
        return response.json()
    except requests.exceptions.ConnectionError:
        logger.error("No internet connection.")
    except requests.exceptions.Timeout:
        logger.error("Request timed out.")
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP error: {e}")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
    return None


def separator(title: str = "") -> None:
    width = 60
    if title:
        print(f"\n{'─' * 4} {title} {'─' * (width - len(title) - 6)}")
    else:
        print("─" * width)


# ─── 1. WEATHER ───────────────────────────────────────────────────────────────

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

WMO_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Icy fog", 51: "Light drizzle", 53: "Drizzle",
    55: "Heavy drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Moderate showers", 82: "Violent showers",
    95: "Thunderstorm", 99: "Thunderstorm with hail"
}


def get_weather(city: str) -> None:
    separator(f"Weather — {city}")

    # Step 1: Geocode city name
    geo_data = fetch_json(GEOCODE_URL, params={"name": city, "count": 1})
    if not geo_data or "results" not in geo_data:
        print(f"  City '{city}' not found.")
        return

    result = geo_data["results"][0]
    lat, lon = result["latitude"], result["longitude"]
    country = result.get("country", "")
    print(f"  Location : {result['name']}, {country}  ({lat}, {lon})")

    # Step 2: Fetch weather
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weathercode",
        "hourly": "temperature_2m",
        "forecast_days": 1,
        "timezone": "auto"
    }
    data = fetch_json(WEATHER_URL, params=params)
    if not data:
        return

    current = data.get("current", {})
    temp     = current.get("temperature_2m", "N/A")
    humidity = current.get("relative_humidity_2m", "N/A")
    wind     = current.get("wind_speed_10m", "N/A")
    code     = current.get("weathercode", -1)
    condition = WMO_CODES.get(code, "Unknown")

    print(f"  Condition : {condition}")
    print(f"  Temp      : {temp} °C")
    print(f"  Humidity  : {humidity} %")
    print(f"  Wind      : {wind} km/h")

    # Show hourly forecast (filter: next 6 hours)
    hourly_times = data.get("hourly", {}).get("time", [])[:6]
    hourly_temps = data.get("hourly", {}).get("temperature_2m", [])[:6]
    if hourly_times:
        print(f"\n  {'Hour':<22} {'Temp (°C)'}")
        print(f"  {'─'*30}")
        for t, temp_h in zip(hourly_times, hourly_temps):
            print(f"  {t:<22} {temp_h}")


# ─── 2. CRYPTO ────────────────────────────────────────────────────────────────

CRYPTO_URL = "https://api.coingecko.com/api/v3/coins/markets"


def get_crypto(search: str = "", top_n: int = 10) -> None:
    separator("Crypto Prices (CoinGecko)")

    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 50,
        "page": 1,
        "sparkline": False
    }
    data = fetch_json(CRYPTO_URL, params=params)
    if not data:
        return

    # Filter by search term
    if search:
        filtered = [c for c in data if search.lower() in c["name"].lower()
                    or search.lower() in c["symbol"].lower()]
        print(f"  Filter: '{search}'  →  {len(filtered)} result(s)\n")
    else:
        filtered = data[:top_n]

    if not filtered:
        print(f"  No coins matched '{search}'.")
        return

    print(f"  {'#':<4} {'Coin':<18} {'Symbol':<8} {'Price (USD)':>14} {'24h Change':>11} {'Market Cap':>18}")
    print(f"  {'─'*75}")
    for i, coin in enumerate(filtered, 1):
        name   = coin.get("name", "")[:17]
        symbol = coin.get("symbol", "").upper()
        price  = coin.get("current_price", 0)
        change = coin.get("price_change_percentage_24h", 0) or 0
        mcap   = coin.get("market_cap", 0)
        arrow  = "▲" if change >= 0 else "▼"
        print(f"  {i:<4} {name:<18} {symbol:<8} ${price:>13,.4f} {arrow}{abs(change):>9.2f}%  ${mcap:>16,.0f}")


# ─── 3. NEWS ──────────────────────────────────────────────────────────────────

NEWS_URL = "https://saurav.tech/NewsAPI/top-headlines/category/technology/us.json"


def get_news(search: str = "", limit: int = 10) -> None:
    separator(f"Top Tech News" + (f" — filter: '{search}'" if search else ""))

    data = fetch_json(NEWS_URL)
    if not data:
        return

    articles = data.get("articles", [])

    # Filter by keyword
    if search:
        articles = [a for a in articles
                    if search.lower() in (a.get("title") or "").lower()
                    or search.lower() in (a.get("description") or "").lower()]

    articles = articles[:limit]

    if not articles:
        print(f"  No articles matched '{search}'.")
        return

    for i, article in enumerate(articles, 1):
        title  = article.get("title", "No title")
        source = article.get("source", {}).get("name", "Unknown")
        url    = article.get("url", "")
        desc   = article.get("description", "") or ""
        pub    = article.get("publishedAt", "")[:10]

        print(f"\n  [{i}] {title}")
        print(f"       Source : {source}  |  Date: {pub}")
        if desc:
            print(f"       {desc[:120]}{'...' if len(desc) > 120 else ''}")
        print(f"       URL    : {url}")


# ─── MENU ─────────────────────────────────────────────────────────────────────

MENU = """
╔══════════════════════════════════════════╗
║     API Integration — Weather/Crypto/News ║
╠══════════════════════════════════════════╣
║  1. Weather lookup (by city)             ║
║  2. Crypto prices (search/filter)        ║
║  3. Top Tech News (search/filter)        ║
║  4. Exit                                 ║
╚══════════════════════════════════════════╝
"""


def main():
    print(MENU)
    while True:
        choice = input("Enter choice (1-4): ").strip()

        if choice == "1":
            city = input("Enter city name (e.g. Mumbai, London): ").strip()
            if city:
                get_weather(city)

        elif choice == "2":
            search = input("Search coin name/symbol (leave blank for top 10): ").strip()
            get_crypto(search=search)

        elif choice == "3":
            keyword = input("Filter news by keyword (leave blank for all): ").strip()
            get_news(search=keyword)

        elif choice == "4":
            print("Goodbye!")
            logger.info("Session ended.")
            break

        else:
            print("Invalid choice. Enter 1–4.")

        print()


if __name__ == "__main__":
    main()