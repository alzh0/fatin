"""Combine classifier probability and rule hits into the final فَطِن verdict.
Mirrored in app/static/js/scorer.js (parameters are exported with the model)."""
from rules.engine import rule_score

RISKY_LINK_RULES = {"url_shortener", "url_ip_host", "url_punycode", "url_lookalike", "url_suspicious_tld", "url_many_subdomains"}

DEFAULTS = {
    "w_classifier": 0.5,      # tuned by model/train.py
    "critical_floor": 70,     # a critical rule (OTP request, look-alike link...) forces at least this score
    "official_cap": 30,       # only official links + no critical/risky signs -> cap the score
    "suspicious_at": 35,
    "scam_at": 65,
}


def combine(prob: float, hits: list[dict], params: dict = DEFAULTS) -> dict:
    rs = rule_score(hits)
    w = params["w_classifier"]
    score = w * prob * 100 + (1 - w) * rs
    ids = {h["rule_id"] for h in hits}
    critical = any(h["severity"] == "critical" for h in hits)
    risky_link = bool(ids & RISKY_LINK_RULES)
    if critical:
        score = max(score, params["critical_floor"])
    elif "url_official" in ids and not risky_link:
        score = min(score, params["official_cap"])
    score = max(0.0, min(100.0, score))
    if score >= params["scam_at"]:
        verdict = "scam"
    elif score >= params["suspicious_at"]:
        verdict = "suspicious"
    else:
        verdict = "safe"
    return {"score": round(score), "verdict": verdict, "rule_score": round(rs, 1), "classifier_prob": round(prob, 4)}
