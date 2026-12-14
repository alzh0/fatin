"""Real links of well-known organisations pass; look-alikes of them are caught."""
import pytest

from rules.engine import get_engine

OFFICIAL = [
    "https://my.stc/sawa-like-plus",  # stc's own .stc domain
    "https://www.stc.com.sa/offers",
    "https://www.absher.sa",
    "https://www.bsf.sa/ar",
]
LOOKALIKE = [
    "https://stc-sa.com/offer",
    "https://my-stc.com/pay",
    "https://mystc.sa-offer.com",
    "http://my.stc.verify-login.com/a",
    "https://absher-gov.info",
    "https://mystc.xyz",
]


@pytest.mark.parametrize("url", OFFICIAL)
def test_official_link_passes(url):
    flags = get_engine().analyze_url(url)[2]
    assert "url_official" in flags and "url_lookalike" not in flags


@pytest.mark.parametrize("url", LOOKALIKE)
def test_lookalike_is_caught(url):
    flags = get_engine().analyze_url(url)[2]
    assert "url_lookalike" in flags and "url_official" not in flags


def test_other_alphabet_letters_are_not_official():
    flags = get_engine().analyze_url("https://mу.stc/offer")  # Cyrillic u instead of y
    flags = flags[2]
    assert "url_official" not in flags and "url_punycode" in flags
