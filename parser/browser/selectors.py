"""Централизованные селекторы для hh.ru (Page Object Model)"""


class LoginPageSelectors:
    """Селекторы страницы авторизации"""

    LOGIN_BUTTON = 'text="Войти"'
    EMAIL_BUTTON = 'text="Почта"'
    PASSWORD_LOGIN_BUTTON = 'text="Войти с паролем"'
    SUBMIT_LOGIN = 'text="Войти"'

    EMAIL_INPUT = '[data-qa="applicant-login-input-email"]'
    PASSWORD_INPUT = '[data-qa="applicant-login-input-password"]'


class SearchPageSelectors:
    """Селекторы страницы поиска вакансий"""

    TITLE_H1 = 'h1[data-qa="title"]'

    VACANCY_CARD = '[data-qa="vacancy-serp__vacancy"]'
    VACANCY_TITLE = '[data-qa="serp-item__title"]'
    VACANCY_EMPLOYER = '[data-qa="vacancy-serp__vacancy-employer"]'
    VACANCY_EMPLOYER_TEXT = '[data-qa="vacancy-serp__vacancy-employer-text"]'
    VACANCY_SALARY = '[class*="compensation-labels"] span.magritte-text_typography-label-1-regular'
    VACANCY_SALARY_LEGACY = '[data-qa="vacancy-serp__vacancy-compensation"]'
    VACANCY_SNIPPET_REQUIREMENT = '[data-qa="vacancy-serp__vacancy_snippet_requirement"]'
    VACANCY_SNIPPET_RESPONSIBILITY = '[data-qa="vacancy-serp__vacancy_snippet_responsibility"]'

    PAGER_NEXT = 'a[data-qa="pager-next"]'
    PAGE_BUTTON = 'a[data-qa="pager-page"]'
    PAGE_BUTTON_HREF_PATTERN = '&page={page}&'
    PAGE_BUTTON_HREF_PATTERN_START = '?page={page}&'


class VacancyPageSelectors:
    """Селекторы страницы вакансии"""

    DESCRIPTION = '[data-qa="vacancy-description"]'
    RESPONSE_BUTTON = 'a:has-text("Откликнуться"), button:has-text("Откликнуться")'

    RESPONSE_SUCCESS_INDICATORS = [
        'text="Вы откликнулись"',
        'text="Отклик отправлен"',
        'a:has-text("Вы откликнулись")',
        'button:has-text("Вы откликнулись")',
    ]

    COVER_LETTER_INPUT = '[data-qa="vacancy-response-popup-form-letter-input"]'
    SUBMIT_BUTTON = 'button[data-qa="vacancy-response-submit-popup"]'

    ADDITIONAL_QUESTIONS_TEXT = [
        'text="Для отклика необходимо ответить на несколько вопросов работодателя"',
        'text="ответить на несколько вопросов"',
    ]
    QUESTION_INPUTS = (
        'form input[type="text"], '
        'form textarea:not([data-qa="vacancy-response-popup-form-letter-input"])'
    )
    QUESTION_LABELS = 'form label:has-text("вопрос"), form label:has-text("Вопрос")'


class DialogSelectors:
    """Селекторы модальных окон и диалогов"""

    COUNTRY_DIALOG = '[data-qa="country-confirmation"]'
    COUNTRY_DIALOG_RELOCATION = '[data-qa="relocation-warning-title"]'
    COUNTRY_DIALOG_TEXT = 'text="откликаетесь в другой стране"'
    COUNTRY_DIALOG_ALT_TEXT = 'text="в другой стране"'
    COUNTRY_CONFIRM_BUTTONS = [
        'button[data-qa="relocation-warning-confirm"]',
        'button:has-text("Всё равно откликнуться")',
        'button:has-text("Да")',
        'button:has-text("Подтвердить")',
        'button:has-text("Продолжить")',
    ]


class CaptchaPageSelectors:
    """Селекторы страницы капчи"""

    CAPTCHA_PICTURE = '[data-qa="account-captcha-picture"]'
    CAPTCHA_INPUT = '[data-qa="account-captcha-input"]'
    CAPTCHA_FORM = 'form:has([data-qa="account-captcha-picture"])'
