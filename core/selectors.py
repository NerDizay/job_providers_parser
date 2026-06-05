"""Централизованные селекторы для hh.ru (Page Object Model)"""


class LoginPageSelectors:
    """Селекторы страницы авторизации"""
    
    # Кнопки навигации
    LOGIN_BUTTON = 'text="Войти"'
    EMAIL_BUTTON = 'text="Почта"'
    PASSWORD_LOGIN_BUTTON = 'text="Войти с паролем"'
    SUBMIT_LOGIN = 'text="Войти"'
    
    # Поля ввода
    EMAIL_INPUT = '[data-qa="applicant-login-input-email"]'
    PASSWORD_INPUT = '[data-qa="applicant-login-input-password"]'


class SearchPageSelectors:
    """Селекторы страницы поиска вакансий"""
    
    # Заголовок с количеством вакансий
    TITLE_H1 = 'h1[data-qa="title"]'
    
    # Карточки вакансий
    VACANCY_CARD = '[data-qa="vacancy-serp__vacancy"]'
    VACANCY_TITLE = '[data-qa="serp-item__title"]'
    
    # Кнопки отклика в списке
    RESPONSE_BUTTON = 'a:has-text("Откликнуться")'
    
    # Пагинация
    PAGE_BUTTON = 'a[data-qa="pager-page"]'
    PAGE_BUTTON_HREF_PATTERN = '&page={page}&'
    PAGE_BUTTON_HREF_PATTERN_START = '?page={page}&'


class VacancyPageSelectors:
    """Селекторы страницы вакансии"""
    
    # Кнопка отклика
    RESPONSE_BUTTON = 'a:has-text("Откликнуться"), button:has-text("Откликнуться")'
    
    # Форма отклика
    COVER_LETTER_INPUT = '[data-qa="vacancy-response-popup-form-letter-input"]'
    SUBMIT_BUTTON = 'button[data-qa="vacancy-response-submit-popup"]'
    
    # Индикаторы дополнительных вопросов
    ADDITIONAL_QUESTIONS_TEXT = [
        'text="Для отклика необходимо ответить на несколько вопросов работодателя"',
        'text="ответить на несколько вопросов"',
    ]
    QUESTION_INPUTS = (
        'form input[type="text"], '
        'form textarea:not([data-qa="vacancy-response-popup-form-letter-input"])'
    )
    QUESTION_LABELS = 'form label:has-text("вопрос"), form label:has-text("Вопрос")'


class QuestionPageSelectors:
    """Селекторы страницы с вопросами от работодателя"""
    
    # Контейнеры
    MAIN_CONTENT = '[data-qa="main-content"]'
    TITLE_CONTAINER = '[data-qa="title-container"]'
    TEST_DESCRIPTION = '[data-qa="test-description"]'
    EMPLOYER_ASKING_SECTION = '[data-qa="employer-asking-for-test"]'
    
    # Вопросы
    TASK_BODY = '[data-qa="task-body"]'
    TASK_QUESTION = '[data-qa="task-question"]'
    
    # Поля ввода
    TEXTAREA_WRAPPER = '[data-qa="textarea-wrapper"]'
    TEXTAREA_NATIVE = '[data-qa="textarea-native-wrapper"]'
    TEXTAREA_FIELD = 'textarea[name^="task_"][name$="_text"]'
    
    # Checkbox
    CHECKBOX_CONTAINER = '[data-qa="checkbox-container"]'
    CHECKBOX_INPUT = 'input[name^="task_"][type="checkbox"]'
    CHECKBOX_CELL = '[data-qa="cell"]'
    
    # Radio
    RADIO_INPUT = 'input[name^="task_"][type="radio"]'
    
    # Форма
    RESPONSE_FORM = 'form[name="vacancy_response"]'
    FORM_ID = '#RESPONSE_MODAL_FORM_ID'
    
    # Кнопки отправки
    SUBMIT_BUTTONS = [
        'button:has-text("Откликнуться")',
        'button:has-text("Отправить")',
        'button[type="submit"]',
    ]


class DialogSelectors:
    """Селекторы модальных окон и диалогов"""
    
    # Подтверждение страны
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
    COUNTRY_CANCEL_BUTTON = 'button[data-qa="relocation-warning-abort"]'
    
    # Сопроводительное письмо
    COVER_LETTER_DIALOG_SUBMIT = [
        'button:has-text("Откликнуться")',
        'button:has-text("Отправить")',
    ]


class CaptchaPageSelectors:
    """Селекторы страницы капчи"""
    
    # Основные индикаторы капчи
    CAPTCHA_TITLE = '[data-qa="title"]'  # "Подтвердите, что вы не робот"
    CAPTCHA_PICTURE = '[data-qa="account-captcha-picture"]'
    CAPTCHA_INPUT = '[data-qa="account-captcha-input"]'
    CAPTCHA_SUBMIT = '[data-qa="account-captcha-submit"]'
    CAPTCHA_ERROR = '[data-qa="account-captcha-error"]'
    CAPTCHA_RENEW = '[data-qa="captcha-renew-text"]'
    
    # Форма капчи
    CAPTCHA_FORM = 'form:has([data-qa="account-captcha-picture"])'
    
    # Текст для проверки
    CAPTCHA_TITLE_TEXT = 'Подтвердите, что вы не робот'
