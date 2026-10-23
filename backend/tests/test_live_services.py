"""Integration and unit tests for LiveDataService (Weather, Forex, Gold, Search)."""

from unittest.mock import patch
from adix.services.live_data import LiveDataService


def test_answer_weather_query_dhaka():
    mock_weather = {
        "success": True,
        "source": "Open-Meteo",
        "city": "Dhaka",
        "city_bn": "ঢাকা",
        "temperature_c": 28.5,
        "humidity_pct": 70,
        "wind_speed_kmh": 12.0,
        "condition_en": "Partly cloudy",
        "condition_bn": "আংশিক মেঘলা",
    }
    with patch.object(LiveDataService, "get_weather", return_value=mock_weather):
        svc = LiveDataService.get_instance()
        en_text, modules = svc.answer_market_or_info_query("weather in Dhaka today", target_lang="en")
        assert "28.5°C" in en_text
        assert "Dhaka" in en_text
        assert any(m["name"] == "live_weather_api" for m in modules)

        bn_text, bn_modules = svc.answer_market_or_info_query("ঢাকার আবহাওয়া কেমন", target_lang="bn")
        assert "28.5°C" in bn_text or "২৮.৫" in bn_text
        assert "ঢাকা" in bn_text


def test_answer_forex_query_usd_bdt():
    mock_forex = {
        "success": True,
        "source": "Open-ER-API",
        "base": "USD",
        "rates": {"BDT": 121.50, "EUR": 0.92},
        "usd_to_bdt": 121.50,
        "timestamp_utc": "2026-10-23T05:00:00Z",
    }
    with patch.object(LiveDataService, "get_exchange_rates", return_value=mock_forex):
        svc = LiveDataService.get_instance()
        en_text, modules = svc.answer_market_or_info_query("what is the current USD to BDT exchange rate?", target_lang="en")
        assert "121.5" in en_text
        assert "BDT" in en_text
        assert any(m["name"] == "live_forex_api" for m in modules)

        bn_text, _ = svc.answer_market_or_info_query("ডলার রেট কত আজকে?", target_lang="bn")
        assert "121.5" in bn_text or "ডলার" in bn_text


def test_answer_gold_query():
    mock_gold = {
        "success": True,
        "source": "Gold-API",
        "spot_usd_per_ounce": 2720.00,
        "spot_bdt_per_bhori": 122400,
        "indicative_bdt_per_bhori_22k": 138000,
        "usd_to_bdt_used": 121.50,
        "retrieved_at": "2026-10-23T05:00:00Z",
    }
    with patch.object(LiveDataService, "get_gold_price", return_value=mock_gold):
        svc = LiveDataService.get_instance()
        en_text, modules = svc.answer_market_or_info_query("what is gold price per bhori?", target_lang="en")
        assert "2,720.00" in en_text or "2720" in en_text
        assert "122,400" in en_text or "138,000" in en_text
        assert any(m["name"] == "live_gold_api" for m in modules)

        bn_text, _ = svc.answer_market_or_info_query("সোনার দাম কত ভরি?", target_lang="bn")
        assert "আদিব" in bn_text
        assert "স্পট" in bn_text or "সোনা" in bn_text


def test_answer_web_search():
    mock_search = {
        "success": True,
        "provider": "DuckDuckGo",
        "results": [
            {
                "title": "Python 3.13 Release",
                "snippet": "Python 3.13 includes a free-threaded build mode and improved interactive interpreter.",
                "url": "https://python.org",
            }
        ],
    }
    with patch.object(LiveDataService, "web_search", return_value=mock_search):
        svc = LiveDataService.get_instance()
        res_text, modules = svc.answer_market_or_info_query("search for Python 3.13 features", target_lang="en")
        assert "Python 3.13" in res_text
        assert any(m["name"] == "duckduckgo_search" for m in modules)
