"""Combine classifier probability and rule hits into the final فَطِن verdict.
Mirrored in app/static/js/scorer.js (parameters are exported with the model)."""
import re

from rules.engine import rule_score

# Long messages are also read in overlapping word windows and the highest probability counts, so a scam buried in a
# long harmless chat is not averaged away (and the AI model, which reads 128 tokens, sees every part).
# Mirrored in app/static/js/scorer.js and FatinEngine.java.
_WS = re.compile(r"[ \t\n\r]+")
WIN_MAX_WORDS, WIN_SIZE, WIN_STEP = 80, 60, 30


def windows(text: str) -> list[str]:
    words = [w for w in _WS.split(text) if w]
    if len(words) <= WIN_MAX_WORDS:
        return [text]
    out, i = [text], 0
    while True:
        out.append(" ".join(words[i:i + WIN_SIZE]))
        if i + WIN_SIZE >= len(words):
            return out
        i += WIN_STEP


def window_prob(text: str, prob) -> float:
    """prob: text -> probability."""
    return max(prob(t) for t in windows(text))

RISKY_LINK_RULES = {"url_shortener", "url_ip_host", "url_punycode", "url_lookalike", "url_suspicious_tld", "url_many_subdomains",
                    "url_at_trick", "url_brand_in_path", "url_free_hosting", "url_random_domain", "url_bait_words"}

DEFAULTS = {
    "w_classifier": 0.5,      # tuned by model/train.py
    "critical_floor": 70,     # a critical rule (OTP request, look-alike link...) forces at least this score
    "official_cap": 30,       # only official links + no critical/risky signs -> cap the score
    "suspicious_at": 35,
    "scam_at": 65,
    # Context model only: a word-pattern critical rule (not a link fact) forces the floor
    # only when the model gives at least this probability. 0 keeps the old behaviour.
    "veto_below": 0.0,
    "vetoable": ["otp_share_request", "credential_request", "combo_urgent_request"],
}


def combine(prob: float, hits: list[dict], params: dict = DEFAULTS) -> dict:
    rs = rule_score(hits)
    w = params["w_classifier"]
    score = w * prob * 100 + (1 - w) * rs
    ids = {h["rule_id"] for h in hits}
    veto = prob < params.get("veto_below", 0.0)
    vetoable = set(params.get("vetoable", ()))
    critical = any(h["severity"] == "critical" and not (veto and h["rule_id"] in vetoable) for h in hits)
    risky_link = bool(ids & RISKY_LINK_RULES)
    if critical:
        score = max(score, params["critical_floor"])
    elif ("url_official" in ids or "combo_code_notice" in ids) and not risky_link:
        score = min(score, params["official_cap"])
    score = max(0.0, min(100.0, score))
    if score >= params["scam_at"]:
        verdict = "scam"
    elif score >= params["suspicious_at"]:
        verdict = "suspicious"
    else:
        verdict = "safe"
    return {"score": round(score), "verdict": verdict, "rule_score": round(rs, 1), "classifier_prob": round(prob, 4)}
