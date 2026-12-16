"""Live knowledge from free, key-less public APIs."""

from __future__ import annotations

import urllib.parse
from typing import TYPE_CHECKING, Any

import httpx

from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext

UA = {"User-Agent": "OpenVision/0.1 (personal assistant)"}
WEATHER_CODES = {0: "clear", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog",
                 51: "drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 71: "snow",
                 80: "showers", 95: "thunderstorm"}


def _get(url: str, **params: Any) -> Any:
    try:
        r = httpx.get(url, params=params, headers=UA, timeout=15, follow_redirects=True)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ToolError(f"Request failed: {exc}") from exc


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def weather(ctx: ToolContext, city: str, days: int = 3) -> str:
        """Current weather and forecast for a city (Open-Meteo, no key needed).

        Args:
            city: City name, e.g. "San Salvador".
            days: Forecast days (1-7).
        """
        geo = _get("https://geocoding-api.open-meteo.com/v1/search", name=city, count=1)
        if not geo.get("results"):
            raise ToolError(f"City not found: {city}")
        place = geo["results"][0]
        data = _get("https://api.open-meteo.com/v1/forecast", latitude=place["latitude"],
                    longitude=place["longitude"], current_weather="true", timezone="auto",
                    daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                          "weathercode", forecast_days=max(1, min(days, 7)))
        cur = data["current_weather"]
        lines = [f"{place['name']}, {place.get('country', '')}: {cur['temperature']}°C, "
                 f"{WEATHER_CODES.get(cur['weathercode'], 'code ' + str(cur['weathercode']))}, "
                 f"wind {cur['windspeed']} km/h"]
        d = data["daily"]
        for i, day in enumerate(d["time"]):
            lines.append(f"{day}: {d['temperature_2m_min'][i]}–{d['temperature_2m_max'][i]}°C, "
                         f"rain {d['precipitation_probability_max'][i]}%")
        return "\n".join(lines)

    @reg.tool()
    def wikipedia_summary(ctx: ToolContext, topic: str, language: str = "es") -> str:
        """Short Wikipedia summary of a topic.

        Args:
            topic: Article title or subject.
            language: Wikipedia language code.
        """
        title = urllib.parse.quote(topic.replace(" ", "_"))
        data = _get(f"https://{language}.wikipedia.org/api/rest_v1/page/summary/{title}")
        return f"{data.get('title')}\n{data.get('extract', 'No summary.')}\n" \
               f"{data.get('content_urls', {}).get('desktop', {}).get('page', '')}"

    @reg.tool()
    def currency_convert(ctx: ToolContext, amount: float, from_currency: str,
                         to_currency: str) -> str:
        """Convert money using European Central Bank rates (frankfurter.app).

        Args:
            amount: Amount.
            from_currency: ISO code, e.g. "USD".
            to_currency: ISO code, e.g. "EUR".
        """
        data = _get("https://api.frankfurter.app/latest", amount=amount,
                    **{"from": from_currency.upper(), "to": to_currency.upper()})
        value = data["rates"][to_currency.upper()]
        return f"{amount} {from_currency.upper()} = {value} {to_currency.upper()} " \
               f"({data['date']})"

    @reg.tool()
    def define_word(ctx: ToolContext, word: str, language: str = "en") -> str:
        """Dictionary definition of a word (English by default).

        Args:
            word: The word.
            language: Language code supported by dictionaryapi.dev (en, es...).
        """
        data = _get(f"https://api.dictionaryapi.dev/api/v2/entries/{language}/"
                    f"{urllib.parse.quote(word)}")
        out = []
        for meaning in data[0].get("meanings", [])[:3]:
            for d in meaning.get("definitions", [])[:2]:
                out.append(f"({meaning['partOfSpeech']}) {d['definition']}")
        return f"{word}:\n" + "\n".join(out)

    @reg.tool()
    def hacker_news_top(ctx: ToolContext, count: int = 10) -> str:
        """Top stories on Hacker News right now (tech news).

        Args:
            count: Number of stories (1-20).
        """
        ids = _get("https://hacker-news.firebaseio.com/v0/topstories.json")[:max(1, min(count,
                                                                                         20))]
        lines = []
        for i in ids:
            item = _get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json")
            lines.append(f"▲{item.get('score', 0)} {item.get('title')}\n   "
                         f"{item.get('url', 'https://news.ycombinator.com/item?id=' + str(i))}")
        return "\n".join(lines)

    @reg.tool()
    def github_repo_info(ctx: ToolContext, repo: str) -> str:
        """Stars, forks, language and description of a public GitHub repository.

        Args:
            repo: "owner/name".
        """
        d = _get(f"https://api.github.com/repos/{repo.strip('/')}")
        return (f"{d['full_name']}: ⭐ {d['stargazers_count']} · 🍴 {d['forks_count']} · "
                f"{d.get('language')}\n{d.get('description') or ''}\nupdated {d['pushed_at']}")

    @reg.tool()
    def country_info(ctx: ToolContext, country: str) -> str:
        """Capital, population, currency and languages of a country.

        Args:
            country: Country name.
        """
        d = _get(f"https://restcountries.com/v3.1/name/{urllib.parse.quote(country)}")[0]
        cur = ", ".join(f"{v['name']} ({k})" for k, v in d.get("currencies", {}).items())
        return (f"{d['name']['common']}: capital {', '.join(d.get('capital', []))}, "
                f"population {d['population']:,}, currency {cur}, languages "
                f"{', '.join(d.get('languages', {}).values())}")

    @reg.tool()
    def public_holidays(ctx: ToolContext, country_code: str, year: int = 0) -> str:
        """Public holidays of a country (Nager.Date).

        Args:
            country_code: ISO 2-letter code, e.g. "SV", "MX", "ES".
            year: Year (default: current).
        """
        import datetime

        y = year or datetime.date.today().year
        data = _get(f"https://date.nager.at/api/v3/PublicHolidays/{y}/{country_code.upper()}")
        return "\n".join(f"{h['date']}: {h['localName']}" for h in data) or "None found."
