"""Local server for the فَطِن web app (laptop demo).

    python -m app.server            -> http://localhost:8000

The detector itself runs in the browser; this server only serves static files,
plus an optional /api/analyze endpoint that uses the Python engine (handy for
testing and scripting). No internet access is needed or used.
"""
import argparse
import socket

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pathlib import Path

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="فَطِن", docs_url="/api/docs", redoc_url=None)


class AnalyzeIn(BaseModel):
    text: str = Field(max_length=100_000)  # reject huge bodies; only the first MAX_TEXT chars are analyzed


_clf = None


@app.post("/api/analyze")
def api_analyze(body: AnalyzeIn):
    global _clf
    import joblib

    from model.scoring import combine, window_prob
    from rules.engine import MAX_TEXT, analyze

    text = body.text[:MAX_TEXT]
    if _clf is None:
        _clf = joblib.load(Path(__file__).resolve().parents[1] / "model/artifacts/fatin_clf.joblib")
    prob = window_prob(text, lambda t: float(_clf["pipeline"].predict_proba([t])[0, 1]))
    rules = analyze(text)
    return {**combine(prob, rules["hits"], _clf["params"]), "hits": rules["hits"], "urls": rules["urls"]}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")


def _lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def main():
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true", help="also serve on your local network (open it from a phone on the same Wi-Fi)")
    a = ap.parse_args()
    host = "0.0.0.0" if a.lan else "127.0.0.1"
    print(f"\n  فَطِن is running:  http://localhost:{a.port}")
    if a.lan and _lan_ip():
        print(f"  On your phone (same Wi-Fi):  http://{_lan_ip()}:{a.port}")
    print("  Press Ctrl+C to stop.\n")
    uvicorn.run(app, host=host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
