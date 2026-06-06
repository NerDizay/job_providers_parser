"""Playwright: браузер, humanizer, капча, селекторы, отклики."""

from parser.browser.application import ApplicationDialogs, ApplicationScreen
from parser.browser.browser import Browser
from parser.browser.captcha import is_captcha_present, resolve_captcha_if_present
from parser.browser.humanizer import DelayType, PageHumanizer, ProfileType
from parser.browser.selectors import (
    CaptchaPageSelectors,
    DialogSelectors,
    LoginPageSelectors,
    SearchPageSelectors,
    VacancyPageSelectors,
)

__all__ = [
    "Browser",
    "PageHumanizer",
    "ProfileType",
    "DelayType",
    "ApplicationScreen",
    "ApplicationDialogs",
    "is_captcha_present",
    "resolve_captcha_if_present",
    "LoginPageSelectors",
    "SearchPageSelectors",
    "VacancyPageSelectors",
    "DialogSelectors",
    "CaptchaPageSelectors",
]
