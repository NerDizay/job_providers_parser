"""Тесты HTTP-клиента hh.ru."""

from parser.hh_client import parse_apply_payload, parse_popup_payload, resolve_hh_base_url


def test_resolve_hh_base_url_from_regions_cookie() -> None:
    cookies = [{"name": "regions", "domain": "tomsk.hh.ru", "value": "1"}]
    assert resolve_hh_base_url(cookies) == "https://tomsk.hh.ru"


def test_resolve_hh_base_url_fallback() -> None:
    assert resolve_hh_base_url([]) == "https://hh.ru"


def test_parse_popup_payload_quick_response() -> None:
    payload = {
        "type": "quickResponse",
        "body": {
            "resume_hash": "abc123",
            "vacancy_id": "133220767",
            "letterRequired": False,
            "responseStatus": {
                "by_country_applicant_visibility": {"responseAllowed": True},
            },
        },
    }
    info = parse_popup_payload(payload)
    assert info is not None
    assert info.resume_hash == "abc123"
    assert info.vacancy_id == "133220767"
    assert info.letter_required is False
    assert info.response_allowed is True


def test_parse_popup_payload_questions_page() -> None:
    assert parse_popup_payload({}) is None
    assert parse_popup_payload({"type": "fullPage"}) is None


def test_parse_apply_payload_success() -> None:
    result = parse_apply_payload({"success": "true", "topic_id": "1"})
    assert result.success is True

    result = parse_apply_payload({"success": False})
    assert result.success is False
