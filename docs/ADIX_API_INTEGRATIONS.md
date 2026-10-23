# ADIX External API & Provider Integrations

This document catalogues every external provider, API protocol, authentication mechanism, data validation rule, and error handling policy implemented in ADIX.

---

## 1. Live Providers Summary

| Provider | Purpose | Endpoint | Auth | Rate Limit / Timeout | Error Policy |
|---|---|---|---|---|---|
| **Open-Meteo** | Live Weather & Forecasts | `https://api.open-meteo.com/v1/forecast` | None (Free/Open) | 6.0s timeout, cached 10m | Return explicit failure notice; no fake temperatures. |
| **Open-ER API** | Currency Exchange (USD/BDT) | `https://open.er-api.com/v6/latest/{base}` | None (Free/Open) | 6.0s timeout, cached 15m | Inform user exchange rates are unavailable; no hardcoded rates. |
| **Gold-API** | Spot Precious Metals | `https://api.gold-api.com/price/XAU` | None (Free/Open) | 6.0s timeout, cached 10m | Report live spot query failed; no invented bhori rates. |
| **DuckDuckGo** | Live Web Search | `https://html.duckduckgo.com/html/` | None (Public POST) | 6.0s timeout, cached 5m | Return explicit zero results / offline error. |
| **Arbeitnow API**| Live Job Vacancies | `https://www.arbeitnow.com/api/job-board-api`| None (Open Public) | 10.0s timeout, cached 1h | Prioritize live roles; fallback to local verified fixtures only if offline. |

---

## 2. API Details & Data Normalization

### 2.1 Weather Integration (Open-Meteo)
- **Parameters**: `latitude`, `longitude`, `current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m`.
- **Supported Cities**: Pre-configured coordinates for Dhaka (`23.8103, 90.4125`), Chittagong, Sylhet, Rajshahi, Khulna, Barisal, Rangpur, London, and New York.
- **Normalization**: Translates WMO weather code (0–95) into localized English and Bengali conditions (e.g. Code 0 -> "Clear sky" / "পরিষ্কার আকাশ").

### 2.2 Currency Exchange (Open-ER API)
- **Base Currency**: `USD` default; accepts arbitrary valid ISO currency codes.
- **Data Validation**: Validates HTTP 200, checks `result == "success"`, verifies `rates` dictionary contains `BDT` and is a finite positive float.
- **Localization**: Formatted for both English and Bengali conversational prompts with exact timestamps.

### 2.3 Gold & Precious Metals (Gold-API)
- **International Spot**: Fetches XAU spot USD price per troy ounce.
- **Unit Conversion**:
  - $1 \text{ troy ounce} = 31.1034768 \text{ grams}$.
  - $1 \text{ bhori} = 11.664 \text{ grams}$.
  - Computes spot BDT per bhori using live USD/BDT rate from Open-ER.
  - Computes 22K hallmark indicative retail price ($+12\%$ artisan hallmark and trade markup) and 21K hallmark retail price ($+7\%$).
- **Transparency**: Answers explicitly cite international spot source, live USD exchange rate used, and clearly separate raw spot from Bangladesh jeweller association retail conventions.

### 2.4 Web Search (DuckDuckGo HTML)
- **Protocol**: HTTP POST to DuckDuckGo HTML endpoint with standard browser User-Agent.
- **Scraping & Normalization**: Strips HTML tags, extracts top snippets, page titles, and verified URLs.
- **Safety**: No arbitrary script execution; sanitized text output only.

### 2.5 Live Career Vacancies (Arbeitnow)
- **API**: Public REST JSON endpoint returning active live vacancies.
- **Fields Extracted**: Job title, company name, remote/workplace type, job location, posting date, application URL, and required technical tags.
- **Skill Extraction**: Automatic skill normalization comparing candidate resume keywords against real job requirements.
