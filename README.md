# ❄️ PalaGuard — Autonomous Overnight Frost Defense Agent

**Team:** ZeroShotFrost | **Event:** WeMakeDevs × AWS Winter Hacks 2026

PalaGuard is an autonomous agritech telemetry and frost-defense agent powered by **AWS Strands Agents**. It solves a critical Indian winter farming problem: standard weather apps report 2-meter air temperature and miss **radiative ground-level frost (*pala*)**, which drops 2°C–3.5°C colder on clear, calm nights and destroys potato, tomato, mustard, and pea crops before dawn.

## How It Works (AWS Strands Architecture)
1. **Live Telemetry Tool (`get_overnight_weather`):** Fetches real-time overnight hourly temperature, dew point, cloud cover, and wind speed via Open-Meteo for any Indian district.
2. **Radiative Frost Physics Tool (`calculate_frost_risk`):** Models ground-surface cooling against crop-specific critical thresholds and computes a 0–100 **Pala Risk Index** plus the exact sub-threshold danger window.
3. **Autonomous Advisory Synthesis (AWS Strands Agent):** Orchestrates both tools to generate a concise, pre-midnight survival protocol (light irrigation, mulching, windward smudging) in **English, Hindi, or Hinglish**, alongside a ready-to-send farmer WhatsApp/SMS alert.

## Tech Stack
* **Agent Framework:** AWS Strands Agents (`strands-agents`)
* **Backend:** Python, FastAPI, Uvicorn
* **Frontend:** Custom Precision Agritech Workspace (HTML/CSS/JS, Chart.js, Leaflet + ESRI Topographic Tiles)
* **Live Data:** Open-Meteo Weather & Geocoding APIs

## Run Locally
```bash
git clone <your-repo-url>
cd palaguard
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt