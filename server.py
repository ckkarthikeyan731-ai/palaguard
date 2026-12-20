from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from agent import fetch_raw_weather, run_palaguard, CROP_THRESHOLDS

app = FastAPI(title="PalaGuard API")


class AnalyzeRequest(BaseModel):
    city: str
    crop: str
    language: str = "English"


def compute_frost_metrics(wx: dict, crop: str) -> dict:
    crit = CROP_THRESHOLDS.get(crop, {"critical_temp": 2.0})["critical_temp"]
    min_temp = wx["min_temp_c"]
    dew = wx["dew_point_at_min_c"]
    wind = wx["wind_at_min_kmh"]
    cloud = wx["cloud_at_min_pct"]

    rad_drop = 0.0
    if cloud < 30:
        rad_drop += 2.0
    elif cloud < 60:
        rad_drop += 1.0
    if wind < 8:
        rad_drop += 1.5
    elif wind < 15:
        rad_drop += 0.5

    ground_temp = round(min_temp - rad_drop, 1)
    dew_spread = round(min_temp - dew, 1)

    score = 0
    if ground_temp <= crit:
        score += 60
    elif ground_temp <= crit + 2.5:
        score += 35
    elif ground_temp <= crit + 5.0:
        score += 15
    if cloud < 35:
        score += 15
    if wind < 10:
        score += 15
    if dew_spread <= 2.5:
        score += 10

    score = min(100, max(5, score))
    level = "CRITICAL" if score >= 70 else ("MODERATE" if score >= 40 else "LOW")
    return {
        "crit": crit,
        "rad_drop": rad_drop,
        "ground_temp": ground_temp,
        "dew_spread": dew_spread,
        "score": score,
        "level": level,
    }


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    return Path("index.html").read_text(encoding="utf-8")


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    try:
        wx = fetch_raw_weather(req.city.strip())
        if "error" in wx:
            return {"error": wx["error"]}
        metrics = compute_frost_metrics(wx, req.crop)
        plan = run_palaguard(req.city.strip(), req.crop, req.language)
        return {
            "weather": wx,
            "metrics": metrics,
            "plan": plan,
        }
    except Exception as e:
        print(f"Backend error: {e}")
        return {"error": f"Agent error: {str(e)}"}