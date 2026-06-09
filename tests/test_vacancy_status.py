"""Тесты парсинга статуса отклика на hh.ru."""

from parser.vacancy_status import (
    EmployerResponseStatus,
    map_negotiation_state,
    parse_employer_response_from_html,
    parse_negotiation_state_from_html,
)

INVITED_SNIPPET = (
    '"negotiations":{"topicList":[{"id":5269048668,'
    '"vacancyId":131098217,"lastState":"INTERVIEW","initialState":"RESPONSE"}]}}'
)

REJECTED_SNIPPET = (
    '"negotiations":{"topicList":[{"id":5346590899,'
    '"vacancyId":133435185,"lastState":"DISCARD","initialState":"RESPONSE"}]}}'
)

RESPONSE_SNIPPET = (
    '"negotiations":{"topicList":[{"id":1,'
    '"vacancyId":999999999,"lastState":"RESPONSE","initialState":"RESPONSE"}]}}'
)


def test_map_negotiation_state_invited() -> None:
    assert map_negotiation_state("INTERVIEW") == EmployerResponseStatus.INVITED
    assert map_negotiation_state("INVITATION") == EmployerResponseStatus.INVITED


def test_map_negotiation_state_rejected() -> None:
    assert map_negotiation_state("DISCARD") == EmployerResponseStatus.REJECTED


def test_map_negotiation_state_unknown() -> None:
    assert map_negotiation_state("RESPONSE") == EmployerResponseStatus.UNKNOWN
    assert map_negotiation_state(None) == EmployerResponseStatus.UNKNOWN


def test_parse_negotiation_state_from_html() -> None:
    assert parse_negotiation_state_from_html(INVITED_SNIPPET, "131098217") == "INTERVIEW"
    assert parse_negotiation_state_from_html(REJECTED_SNIPPET, "133435185") == "DISCARD"
    assert parse_negotiation_state_from_html(RESPONSE_SNIPPET, "999999999") == "RESPONSE"


def test_parse_employer_response_from_html() -> None:
    assert (
        parse_employer_response_from_html(INVITED_SNIPPET, "131098217")
        == EmployerResponseStatus.INVITED
    )
    assert (
        parse_employer_response_from_html(REJECTED_SNIPPET, "133435185")
        == EmployerResponseStatus.REJECTED
    )
    assert (
        parse_employer_response_from_html(RESPONSE_SNIPPET, "999999999")
        == EmployerResponseStatus.UNKNOWN
    )
