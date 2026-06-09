"""HTTP-клиент hh.ru для откликов через cookies (без браузера)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from parser.errors import (
    CaptchaRedirectError,
    RunError,
    UnknownRedirectError,
    VacancyUnavailableError,
)
from parser.settings import HH_BASE_URL


@dataclass(frozen=True)
class PopupInfo:
    resume_hash: str
    vacancy_id: str
    letter_required: bool
    response_allowed: bool


@dataclass(frozen=True)
class ApplyResponse:
    success: bool
    raw: dict[str, Any]


def resolve_hh_base_url(cookies: list[dict[str, Any]]) -> str:
    """Определяет региональный хост (например tomsk.hh.ru) по cookies Playwright."""
    for cookie in cookies:
        if cookie.get("name") == "regions":
            domain = (cookie.get("domain") or "").lstrip(".")
            if domain.endswith("hh.ru"):
                return f"https://{domain}"

    for cookie in cookies:
        domain = (cookie.get("domain") or "").lstrip(".")
        if domain.endswith("hh.ru") and domain != "hh.ru":
            return f"https://{domain}"

    return HH_BASE_URL


def playwright_cookies_to_httpx(cookies: list[dict[str, Any]]) -> httpx.Cookies:
    jar = httpx.Cookies()
    for cookie in cookies:
        domain = cookie.get("domain")
        if not domain or "hh.ru" not in domain:
            continue
        jar.set(
            cookie["name"],
            cookie["value"],
            domain=domain.lstrip("."),
            path=cookie.get("path") or "/",
        )
    return jar


def _extract_xsrf_token(cookies: list[dict[str, Any]]) -> Optional[str]:
    for cookie in cookies:
        if cookie.get("name") == "_xsrf":
            value = cookie.get("value")
            if value:
                return str(value)
    return None


def parse_popup_payload(payload: Any) -> Optional[PopupInfo]:
    if not isinstance(payload, dict):
        return None
    if payload.get("type") != "quickResponse":
        return None

    body = payload.get("body")
    if not isinstance(body, dict):
        return None

    resume_hash = body.get("resume_hash")
    vacancy_id = body.get("vacancy_id")
    if not resume_hash or not vacancy_id:
        return None

    response_status = body.get("responseStatus") or {}
    visibility = response_status.get("by_country_applicant_visibility") or {}
    response_allowed = visibility.get("responseAllowed", True)

    return PopupInfo(
        resume_hash=str(resume_hash),
        vacancy_id=str(vacancy_id),
        letter_required=bool(body.get("letterRequired")),
        response_allowed=bool(response_allowed),
    )


def parse_apply_payload(payload: Any) -> ApplyResponse:
    if not isinstance(payload, dict):
        return ApplyResponse(success=False, raw={})
    success = payload.get("success") in (True, "true", "True")
    return ApplyResponse(success=success, raw=payload)


class HhApplicantClient:
    """Отклик на вакансии через внутренний API сайта hh.ru."""

    _client: httpx.AsyncClient

    def __init__(
        self,
        *,
        base_url: str,
        cookies: list[dict[str, Any]],
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._cookies = playwright_cookies_to_httpx(cookies)
        self._xsrf_token = _extract_xsrf_token(cookies)
        self._timeout = timeout

    async def __aenter__(self) -> "HhApplicantClient":
        self._client = httpx.AsyncClient(
            cookies=self._cookies,
            timeout=self._timeout,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "ru-RU,ru;q=0.9",
            },
        )
        return self

    async def __aexit__(self, *args: object) -> None:
        await self._client.aclose()

    def _ajax_headers(self, *, vacancy_id: str) -> dict[str, str]:
        referer = f"{self.base_url}/vacancy/{vacancy_id}"
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": referer,
            "Origin": self.base_url,
        }
        if self._xsrf_token:
            headers["X-Xsrftoken"] = self._xsrf_token
        return headers

    async def register_interaction(self, vacancy_id: str) -> None:
        url = f"{self.base_url}/shards/vacancy/register_interaction"
        response = await self._client.post(
            url,
            json={"vacancyId": int(vacancy_id)},
            headers={
                **self._ajax_headers(vacancy_id=vacancy_id),
                "Content-Type": "application/json",
            },
        )
        if response.status_code >= 400:
            return

    async def fetch_popup(self, vacancy_id: str) -> Optional[PopupInfo]:
        url = f"{self.base_url}/applicant/vacancy_response/popup"
        response = await self._client.get(
            url,
            params={
                "vacancyId": vacancy_id,
                "isTest": "no",
                "withoutTest": "no",
                "lux": "true",
                "alreadyApplied": "false",
            },
            headers=self._ajax_headers(vacancy_id=vacancy_id),
        )
        self._ensure_authenticated(response)

        if response.status_code >= 400 or not response.content:
            return None

        try:
            payload = response.json()
        except json.JSONDecodeError:
            return None

        return parse_popup_payload(payload)

    async def submit_response(
        self,
        popup: PopupInfo,
        *,
        cover_letter: str = "",
        confirm_country: bool = False,
    ) -> ApplyResponse:
        url = f"{self.base_url}/applicant/vacancy_response/popup"
        form: dict[str, tuple[None, str]] = {
            "resume_hash": (None, popup.resume_hash),
            "vacancy_id": (None, popup.vacancy_id),
            "letterRequired": (None, str(popup.letter_required).lower()),
            "lux": (None, "true"),
            "ignore_postponed": (None, "true"),
            "mark_applicant_visible_in_vacancy_country": (
                None,
                str(confirm_country).lower(),
            ),
            "country_ids": (None, "[]"),
        }
        if popup.letter_required and cover_letter:
            form["letter"] = (None, cover_letter)

        response = await self._client.post(
            url,
            files=form,
            headers=self._ajax_headers(vacancy_id=popup.vacancy_id),
        )
        self._ensure_authenticated(response)

        try:
            payload = response.json()
        except json.JSONDecodeError:
            return ApplyResponse(success=False, raw={"status_code": response.status_code})

        return parse_apply_payload(payload)

    @staticmethod
    def _ensure_no_unexpected_redirect(request_url: str, response: httpx.Response) -> None:
        if not response.history and str(response.url).rstrip("/") == request_url.rstrip("/"):
            return
        final_url = str(response.url)
        if "captcha" in final_url.lower():
            raise CaptchaRedirectError(final_url)
        raise UnknownRedirectError(final_url)

    @staticmethod
    def _ensure_authenticated(response: httpx.Response) -> None:
        if response.status_code in (401, 403):
            try:
                payload = response.json()
            except json.JSONDecodeError:
                payload = {}
            if "authUrl" in payload:
                raise RunError("Сессия hh.ru истекла — выполните авторизацию парсером")
            if response.status_code == 401:
                raise RunError("Сессия hh.ru истекла — выполните авторизацию парсером")

        final_url = str(response.url)
        if "/account/login" in final_url:
            raise RunError("Сессия hh.ru истекла — выполните авторизацию парсером")

    async def fetch_vacancy_page(self, vacancy_id: str) -> str:
        url = f"{self.base_url}/vacancy/{vacancy_id}"
        response = await self._client.get(
            url,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Referer": f"{self.base_url}/",
            },
        )
        self._ensure_no_unexpected_redirect(url, response)
        self._ensure_authenticated(response)
        if response.status_code in (403, 404):
            raise VacancyUnavailableError(
                f"Вакансия {vacancy_id} недоступна: HTTP {response.status_code}"
            )
        if response.status_code >= 400:
            raise RunError(
                f"Не удалось загрузить вакансию {vacancy_id}: HTTP {response.status_code}"
            )
        return response.text
