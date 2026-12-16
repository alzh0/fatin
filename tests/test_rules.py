"""Unit tests for the فَطِن rules and link engine."""
import pytest

from rules.engine import RulesEngine, analyze, normalize, normalize_with_map, rule_score

ENGINE = RulesEngine()


def fired(text):
    return {h["rule_id"] for h in analyze(text)["hits"]}


# ---------------------------------------------------------------- normalization
def test_normalize_arabic_letters_and_digits():
    assert normalize("أإآة ى ٤٨٢") == "اااه ي 482"


def test_normalize_drops_diacritics_and_tatweel():
    assert normalize("حَدِّث بيـــاناتك") == "حدث بياناتك"


def test_index_map_points_back_to_original():
    text = "حَدِّث بياناتك"
    norm, idx = normalize_with_map(text)
    assert len(norm) == len(idx)
    assert text[idx[norm.index("ب")]] == "ب"


# ---------------------------------------------------------------- OTP rules
@pytest.mark.parametrize("text", [
    "ارسل رمز التحقق اللي وصلك على الواتساب",
    "عطني الكود اللي جاك عشان نوقف العملية",
    "وصلك رمز من البنك، عطني اياه",
    "Please send me the verification code you received",
    "Share the OTP with our agent to cancel the transaction",
    "ابعت الكود اللي هيوصلك",
])
def test_otp_request_detected(text):
    assert "otp_share_request" in fired(text)


@pytest.mark.parametrize("text", [
    "رمز التحقق الخاص بك هو 482916. لا تشارك هذا الرمز مع أي شخص",
    "Your verification code is 553201. Do not share this code with anyone.",
])
def test_genuine_otp_is_not_a_request(text):
    hits = fired(text)
    assert "otp_share_request" not in hits
    assert "otp_safety_warning" in hits


# ---------------------------------------------------------------- credentials / data update
def test_credentials_request():
    assert "credential_request" in fired("للتحديث ادخل رقم البطاقة والرقم السري هنا")
    assert "credential_request" in fired("Reply with your card number to reschedule")


def test_data_update_request_gulf():
    assert "data_update_request" in fired("وثق بياناتك الحين")


def test_transaction_notice_not_credentials():
    hits = fired("شراء عبر نقاط البيع: بطاقة مدى 4471* بمبلغ 85.50 ريال لدى بنده")
    assert "credential_request" not in hits


# ---------------------------------------------------------------- urgency / threat / prize / fees / jobs
def test_urgency_and_threat_gulf_dialect():
    hits = fired("حسابك بيتجمد خلال 24 ساعة")
    assert {"threat_phrase", "urgency_phrase"} <= hits


def test_prize():
    assert "prize_lure" in fired("مبروك! رقمك فاز بسحب موسم الرياض")
    assert "prize_lure" in fired("Congratulations! You have won an iPhone")


def test_delivery_fee():
    assert "fee_payment" in fired("شحنتك معلقة، ادفع 9 ريال رسوم إعادة التوصيل")
    assert "fee_payment" in fired("Your parcel could not be delivered due to unpaid customs fee")


def test_job_scam():
    assert "job_offer" in fired("مطلوب موظفين للعمل من المنزل، دخل يومي 500 ريال بدون خبرة")


def test_money_request_story():
    hits = fired("جوالي خربان، حول لي 2000 ريال على هالحساب")
    assert {"money_transfer_request", "new_number_story"} <= hits


# ---------------------------------------------------------------- organization names (word boundaries)
def test_sab_bank_not_matched_inside_hisab():
    # "حساب" (account) contains the letters of "ساب" (SAB bank)
    assert "org_mention" not in fired("حسابك جاهز")


def test_zain_word_is_not_the_telco():
    # "زين" means "okay/good" in Gulf dialect
    assert "org_mention" not in fired("زين، أشوفك بعد المغرب")


def test_org_mention():
    assert "org_mention" in fired("أبشر: تم تجديد الهوية")
    assert "org_mention" in fired("Aramex: your shipment")


# ---------------------------------------------------------------- links
@pytest.mark.parametrize("url,flag", [
    ("https://bit.ly/3abc", "url_shortener"),
    ("http://192.168.10.5/login", "url_ip_host"),
    ("absher-sa.co/renew", "url_lookalike"),
    ("https://alrajhi-secure.top", "url_lookalike"),
    ("absherr.com/vehicle", "url_lookalike"),   # typo-squat
    ("http://xn--absher-9ya.com", "url_punycode"),
    ("prize-now.xyz", "url_suspicious_tld"),
    ("https://www.absher.sa", "url_official"),
    ("moh.gov.sa", "url_official"),
    ("https://sa.zain.com/offers", "url_official"),
])
def test_url_flags(url, flag):
    hits = fired(f"check {url} now")
    assert flag in hits, hits


def test_official_domain_is_not_lookalike():
    hits = fired("التفاصيل على najiz.sa")
    assert "url_official" in hits and "url_lookalike" not in hits


def test_url_span_excludes_trailing_punctuation():
    text = "ادخل هنا: bit.ly/abc."
    res = analyze(text)
    (u,) = res["urls"]
    assert text[u["span"][0]:u["span"][1]] == "bit.ly/abc"


# ---------------------------------------------------------------- combos & scoring
def test_combo_brand_plus_fake_link():
    hits = fired("مصرف الراجحي: حدث بياناتك عبر alrajhi-update.top")
    assert {"combo_brand_fake_link", "combo_link_sensitive"} <= hits


def test_combo_not_fired_for_official_link():
    hits = fired("حدث بياناتك من خلال absher.sa")
    assert "combo_link_sensitive" not in hits


def test_spans_point_to_original_text():
    text = "عاجل: حدّث بياناتك"
    res = analyze(text)
    for h in res["hits"]:
        for (s, e), m in zip(h["spans"], h["matches"]):
            assert text[s:e] == m


def test_rule_score_bounds_and_ordering():
    scam = analyze("عاجل! حسابك بيتجمد، ارسل رمز التحقق على 0551234567 وحدث بياناتك bit.ly/x")
    safe = analyze("هلا والله، وش أخبارك؟")
    assert 0 <= rule_score(safe["hits"]) < 10
    assert rule_score(scam["hits"]) > 90


def test_every_rule_has_category_metadata():
    cats = ENGINE.categories
    for r in ENGINE.rules:
        assert r["category"] in cats, r["id"]
    for k, v in ENGINE.url_rules.items():
        assert v["category"] in cats, k
    for c in ENGINE.combo_rules:
        assert c["category"] in cats, c["id"]


# ---------------------------------------------------------------- slow-input safety (ReDoS)
@pytest.mark.parametrize("chunk", ["a-", "ab-", "a.", "ا ", "1"])
def test_huge_crafted_input_stays_fast(chunk):
    import time

    text = chunk * 30000  # far longer than any real message
    t = time.perf_counter()
    analyze(text)
    assert time.perf_counter() - t < 1.0


def test_obfuscated_link_still_caught_after_regex_bound():
    assert "obfuscated_link" in fired("حدث بياناتك على stc-pay . com الآن")


# ---------------------------------------------------------------- real reports (16 Dec 2026)
def test_frozen_in_normal_text_is_not_a_threat():
    assert "threat_phrase" not in fired("Re: [sara-dev/portfolio] Fix the frozen black hole on PC (PR #4)")
    assert "threat_phrase" not in fired("Dear student, the library will close at 8 PM during the exam period.")


@pytest.mark.parametrize("text", [
    "Your account has been suspended. Verify now.",
    "We have blocked a suspicious transfer of 4500 SAR",
    "Your parcel is currently blocked by local customs.",
    "Failure to confirm will suspend your service.",
    "حسابك في البنك مقفول، حدث بياناتك",
])
def test_real_threats_still_fire(text):
    assert "threat_phrase" in fired(text)


def test_canva_share_link_is_known():
    r = analyze("🔗 PBL-3 | https://canva.link/k3r8wq2mzt5vb هذا التصميم للي عنده صور")
    assert r["urls"][0]["flags"] == ["url_present", "url_official"]


def test_panda_is_not_a_canva_lookalike():
    assert analyze("عرض خاص panda.com.sa/of")["urls"][0]["flags"] == ["url_present", "url_official"]


@pytest.mark.parametrize("text,rule", [
    ("عشان بيجيك القرض برسل رابط وسجل وهات الرمز", "otp_share_request"),
    ("تستقدم خادمه منزليه من مختلف الجنسيات رسوم رمزيه سجل الان", "fee_payment"),
    ("تبي اشتراكات منصات مجانا بس سجل هنا واعطني البيانات الاتيه", "account_details_request"),
])
def test_friend_reported_scams(text, rule):
    assert rule in fired(text)


def test_hat_inside_a_word_is_not_give():
    assert "otp_share_request" not in fired("عرض كارفور: 20% خصم على الإلكترونيهات. استخدم الكود CAR20.")
