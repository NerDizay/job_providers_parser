"""Обработчик ответвлений после клика 'Откликнуться'"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional
from playwright.async_api import Page
from core.selectors import VacancyPageSelectors, DialogSelectors, QuestionPageSelectors
from core.delay_manager import DelayManager
from utils.formatters import TerminalFormatter


@dataclass
class QuestionField:
    """Структура поля вопроса для нейронки"""
    question_id: str  # ID вопроса (task_345346973)
    question_text: str  # Текст вопроса
    field_type: str  # textarea, checkbox, radio
    field_name: str  # name атрибут поля (task_345346973_text)
    field_id: Optional[str] = None  # ID элемента если есть
    options: List[str] = field(default_factory=list)  # Варианты ответов для checkbox/radio
    is_required: bool = True  # Обязательное ли поле


@dataclass
class QuestionsData:
    """Структура всех вопросов вакансии для нейронки"""
    vacancy_url: str = ""
    form_id: str = ""
    questions: List[QuestionField] = field(default_factory=list)
    hidden_fields: dict = field(default_factory=dict)  # Скрытые поля формы (_xsrf, uidPk, etc)


class ResponseVariant(Enum):
    """Варианты после клика 'Откликнуться'"""
    COUNTRY_CONFIRMATION = "country_confirmation"  # Модальное окно о стране
    COVER_LETTER_DIALOG = "cover_letter_dialog"    # Модальное окно с сопроводительным
    COVER_LETTER_PAGE = "cover_letter_page"        # Страница с сопроводительным
    QUESTIONS_PAGE = "questions_page"              # Страница с вопросами
    SIMPLE_RESPONSE = "simple_response"            # Простой отклик без формы


class PostClickHandler:
    """
    Обработчик ответвлений после клика 'Откликнуться'
    
    Определяет какой из 4 вариантов появился и обрабатывает его
    """
    
    def __init__(self, delay_manager: DelayManager = None):
        self.delay_manager = delay_manager or DelayManager()
    
    async def detect_variant(self, page: Page) -> ResponseVariant:
        """
        Определение варианта после клика
        
        Args:
            page: Текущая страница
        
        Returns:
            ResponseVariant - тип появившейся формы
        """
        await self.delay_manager.short_pause(page)
        
        # 1. Проверяем модальное окно о стране (имеет приоритет)
        if await self._has_country_dialog(page):
            return ResponseVariant.COUNTRY_CONFIRMATION
        
        # 2. Проверяем модальное окно с сопроводительным
        if await self._has_cover_letter_dialog(page):
            return ResponseVariant.COVER_LETTER_DIALOG
        
        # 3. Проверяем страницу с вопросами (до сопроводительного)
        if await self._has_questions_page(page):
            return ResponseVariant.QUESTIONS_PAGE
        
        # 4. Проверяем страницу с сопроводительным
        if await self._has_cover_letter_page(page):
            return ResponseVariant.COVER_LETTER_PAGE
        
        # 5. Если ничего не найдено - простой отклик
        return ResponseVariant.SIMPLE_RESPONSE
    
    async def handle_variant(
        self,
        page: Page,
        variant: ResponseVariant,
        cover_letter_text: str = None
    ) -> bool:
        """
        Обработка определенного варианта
        
        Args:
            page: Текущая страница
            variant: Тип варианта
            cover_letter_text: Текст сопроводительного письма
        
        Returns:
            True если отклик успешен, False если нужно пропустить
        """
        if variant == ResponseVariant.COUNTRY_CONFIRMATION:
            return await self._handle_country_dialog(page)
        
        elif variant == ResponseVariant.COVER_LETTER_DIALOG:
            return await self._handle_cover_letter_dialog(page, cover_letter_text)
        
        elif variant == ResponseVariant.COVER_LETTER_PAGE:
            return await self._handle_cover_letter_page(page, cover_letter_text)
        
        elif variant == ResponseVariant.QUESTIONS_PAGE:
            return await self._handle_questions_page(page)
        
        elif variant == ResponseVariant.SIMPLE_RESPONSE:
            TerminalFormatter.print_success("✓ Простой отклик выполнен")
            return True
        
        return False
    
    # === Методы определения ===
    
    async def _has_country_dialog(self, page: Page) -> bool:
        """Проверка модального окна о стране"""
        try:
            # Вариант 1: data-qa="relocation-warning-title" (НОВЫЙ!)
            relocation_dialog = page.locator(DialogSelectors.COUNTRY_DIALOG_RELOCATION).first
            if await relocation_dialog.count() > 0:
                TerminalFormatter.print_info("Найдено окно страны (relocation-warning)")
                return True
            
            # Вариант 2: data-qa="country-confirmation"
            dialog = page.locator(DialogSelectors.COUNTRY_DIALOG).first
            if await dialog.count() > 0:
                TerminalFormatter.print_info("Найдено окно страны (data-qa)")
                return True
            
            # Вариант 3: текст "откликаетесь в другой стране"
            text_dialog = page.locator(DialogSelectors.COUNTRY_DIALOG_TEXT).first
            if await text_dialog.count() > 0:
                TerminalFormatter.print_info("Найдено окно страны (text полный)")
                return True
            
            # Вариант 4: текст "в другой стране" (частичный)
            alt_text = page.locator(DialogSelectors.COUNTRY_DIALOG_ALT_TEXT).first
            if await alt_text.count() > 0:
                TerminalFormatter.print_info("Найдено окно страны (text частичный)")
                return True
            
            return False
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка проверки окна страны: {e}")
            return False
    
    async def _has_cover_letter_dialog(self, page: Page) -> bool:
        """Проверка модального окна с сопроводительным"""
        try:
            # Модальное окно имеет data-qa="vacancy-response-popup-form-letter-input"
            cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            submit_btn = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first
            
            # Модальное окно = есть форма И есть popup-кнопка
            has_form = await cover_input.count() > 0
            has_popup_submit = await submit_btn.count() > 0
            
            return has_form and has_popup_submit
        except Exception:
            return False
    
    async def _has_questions_page(self, page: Page) -> bool:
        """Проверка страницы с вопросами"""
        try:
            # Текст о вопросах
            for indicator in VacancyPageSelectors.ADDITIONAL_QUESTIONS_TEXT:
                elements = page.locator(indicator)
                if await elements.count() > 0:
                    return True
            
            # Label с "вопрос"
            question_labels = page.locator(VacancyPageSelectors.QUESTION_LABELS)
            if await question_labels.count() > 0:
                return True
            
            # Больше одного поля ввода
            all_inputs = page.locator(VacancyPageSelectors.QUESTION_INPUTS)
            if await all_inputs.count() > 1:
                return True
            
            return False
        except Exception:
            return False
    
    async def _has_cover_letter_page(self, page: Page) -> bool:
        """Проверка страницы с сопроводительным"""
        try:
            cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            return await cover_input.count() > 0
        except Exception:
            return False
    
    # === Методы обработки ===
    
    async def _handle_questions_page(self, page: Page) -> bool:
        """Обработка страницы с вопросами от работодателя"""
        # TODO: В будущем здесь будет AI-генерация ответов на вопросы
        # Сейчас собираем структуру вопросов и пропускаем
        
        try:
            TerminalFormatter.print_warning("⚠️  Вакансия требует ответа на вопросы - пропускаем")
            TerminalFormatter.print_info("(В будущем будет реализовано автоматическое заполнение)")
            
            # Собираем структуру вопросов для будущей нейронки
            questions_data = await self._collect_questions_structure(page)
            
            if questions_data:
                TerminalFormatter.print_info(f"\n📊 Структура вопросов (для будущей нейронки):")
                TerminalFormatter.print_info(f"   Всего вопросов: {len(questions_data.questions)}")
                
                for idx, question in enumerate(questions_data.questions, 1):
                    TerminalFormatter.print_info(f"\n   Вопрос {idx}:")
                    TerminalFormatter.print_info(f"     ID: {question.question_id}")
                    TerminalFormatter.print_info(f"     Тип: {question.field_type}")
                    TerminalFormatter.print_info(f"     Текст: {question.question_text[:80]}...")
                    TerminalFormatter.print_info(f"     Field name: {question.field_name}")
                    if question.options:
                        TerminalFormatter.print_info(f"     Варианты: {', '.join(question.options[:3])}")
                
                TerminalFormatter.print_info(f"\n   Скрытые поля формы: {list(questions_data.hidden_fields.keys())}")
            
            return False  # Пропускаем вакансию
            
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка сбора вопросов: {e}")
            return False
    
    async def _collect_questions_structure(self, page: Page) -> Optional[QuestionsData]:
        """
        Сбор структуры всех вопросов на странице для будущей отправки нейронке
        
        Args:
            page: Текущая страница
            
        Returns:
            QuestionsData со структурой вопросов или None если ошибка
        """
        try:
            questions_data = QuestionsData()
            
            # Получаем URL текущей страницы
            questions_data.vacancy_url = page.url
            
            # Собираем скрытые поля формы
            form = page.locator(QuestionPageSelectors.RESPONSE_FORM).first
            if await form.count() > 0:
                hidden_inputs = form.locator('input[type="hidden"]')
                count = await hidden_inputs.count()
                
                for i in range(count):
                    input_elem = hidden_inputs.nth(i)
                    name = await input_elem.get_attribute('name')
                    value = await input_elem.get_attribute('value')
                    if name:
                        questions_data.hidden_fields[name] = value
            
            # Собираем каждый вопрос
            task_bodies = page.locator(QuestionPageSelectors.TASK_BODY)
            task_count = await task_bodies.count()
            
            for i in range(task_count):
                task = task_bodies.nth(i)
                
                # Получаем текст вопроса
                question_elem = task.locator(QuestionPageSelectors.TASK_QUESTION).first
                if await question_elem.count() == 0:
                    continue
                
                question_text = await question_elem.inner_text()
                
                # Ищем textarea
                textareas = task.locator(QuestionPageSelectors.TEXTAREA_FIELD)
                if await textareas.count() > 0:
                    textarea = textareas.first
                    name = await textarea.get_attribute('name')
                    
                    if name:
                        # Извлекаем ID вопроса из name (task_345346973_text -> task_345346973)
                        question_id = name.replace('_text', '')
                        
                        questions_data.questions.append(QuestionField(
                            question_id=question_id,
                            question_text=question_text.strip(),
                            field_type='textarea',
                            field_name=name
                        ))
                    continue
                
                # Ищем checkboxes
                checkboxes = task.locator(QuestionPageSelectors.CHECKBOX_INPUT)
                if await checkboxes.count() > 0:
                    checkbox = checkboxes.first
                    name = await checkbox.get_attribute('name')
                    
                    if name:
                        # Собираем все варианты
                        options = []
                        all_checkboxes = task.locator(QuestionPageSelectors.CHECKBOX_INPUT)
                        checkbox_count = await all_checkboxes.count()
                        
                        for j in range(checkbox_count):
                            cb = all_checkboxes.nth(j)
                            cell = cb.locator('xpath=..//ancestor::label[@data-qa="cell"][1]')
                            if await cell.count() > 0:
                                option_text = await cell.inner_text()
                                options.append(option_text.strip())
                        
                        questions_data.questions.append(QuestionField(
                            question_id=name,
                            question_text=question_text.strip(),
                            field_type='checkbox',
                            field_name=name,
                            options=options
                        ))
                    continue
                
                # Ищем radiobuttons
                radios = task.locator(QuestionPageSelectors.RADIO_INPUT)
                if await radios.count() > 0:
                    radio = radios.first
                    name = await radio.get_attribute('name')
                    
                    if name:
                        # Собираем все варианты
                        options = []
                        all_radios = task.locator(QuestionPageSelectors.RADIO_INPUT)
                        radio_count = await all_radios.count()
                        
                        for j in range(radio_count):
                            rd = all_radios.nth(j)
                            # Ищем текст рядом с радиобаттоном
                            label = rd.locator('xpath=..//ancestor::label[1]')
                            if await label.count() > 0:
                                option_text = await label.inner_text()
                                options.append(option_text.strip())
                        
                        questions_data.questions.append(QuestionField(
                            question_id=name,
                            question_text=question_text.strip(),
                            field_type='radio',
                            field_name=name,
                            options=options
                        ))
            
            return questions_data if questions_data.questions else None
            
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка сбора структуры вопросов: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _get_mock_answer(self, field_index: int) -> str:
        """Получить мокированный ответ для поля"""
        # В будущем здесь будет AI-генерация ответов на основе типа поля
        mock_answers = {
            0: "Здравствуйте! Меня очень заинтересовала эта вакансия. Имею большой опыт в данной области.",
            1: "5 лет",
            2: "Уверенный пользователь",
            3: "Готов к переезду",
            4: "От 100 000 руб.",
        }
        
        return mock_answers.get(field_index, "Опыт работы: 3+ лет, готов к интересным задачам")
    
    async def _handle_country_dialog(self, page: Page) -> bool:
        """Обработка модального окна о стране"""
        try:
            TerminalFormatter.print_warning("⚠️  Найдено окно подтверждения страны!")
            
            # Ищем кнопку подтверждения
            for selector in DialogSelectors.COUNTRY_CONFIRM_BUTTONS:
                confirm_btn = page.locator(selector).first
                if await confirm_btn.count() > 0:
                    TerminalFormatter.print_info(f"Найдена кнопка подтверждения: {selector}")
                    await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД кликом
                    await confirm_btn.click()
                    await self.delay_manager.click_action(page)
                    TerminalFormatter.print_success("✓ Страна подтверждена")
                    
                    # После подтверждения может появиться другая форма
                    # Рекурсивно определяем следующий вариант
                    next_variant = await self.detect_variant(page)
                    TerminalFormatter.print_info(f"После страны появился вариант: {next_variant.value}")
                    return await self.handle_variant(page, next_variant)
            
            TerminalFormatter.print_warning("❌ Кнопка подтверждения страны не найдена!")
            TerminalFormatter.print_info("Доступные кнопки:")
            for selector in DialogSelectors.COUNTRY_CONFIRM_BUTTONS:
                btn = page.locator(selector).first
                count = await btn.count()
                TerminalFormatter.print_info(f"  {selector}: найдено {count}")
            return False
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка обработки окна страны: {e}")
            return False
    
    async def _handle_cover_letter_dialog(self, page: Page, cover_letter_text: str = None) -> bool:
        """Обработка модального окна с сопроводительным"""
        try:
            TerminalFormatter.print_info("📝 Найдено модальное окно с сопроводительным")
            
            cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            submit_btn = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first
            
            # Заполняем сопроводительное
            if cover_letter_text and await cover_input.count() > 0:
                TerminalFormatter.print_info(f"Заполняем сопроводительное: '{cover_letter_text[:50]}...'")
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД действием
                await cover_input.click()
                await self.delay_manager.short_pause(page)  # Задержка между click и fill
                await cover_input.fill(cover_letter_text)
                await self.delay_manager.form_fill(page)
            
            # Отправляем
            if await submit_btn.count() > 0:
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД кликом
                await submit_btn.click()
                await self.delay_manager.click_action(page)
                TerminalFormatter.print_success("✓ Сопроводительное отправлено (dialog)")
                return True
            
            return False
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка обработки dialog с сопроводительным: {e}")
            return False
    
    async def _handle_cover_letter_page(self, page: Page, cover_letter_text: str = None) -> bool:
        """Обработка страницы с сопроводительным"""
        try:
            TerminalFormatter.print_info("📝 Найдена страница с сопроводительным")
            
            cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            submit_btn = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first
            
            # Заполняем сопроводительное
            if cover_letter_text and await cover_input.count() > 0:
                TerminalFormatter.print_info(f"Заполняем сопроводительное: '{cover_letter_text[:50]}...'")
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД действием
                await cover_input.click()
                await self.delay_manager.short_pause(page)  # Задержка между click и fill
                await cover_input.fill(cover_letter_text)
                await self.delay_manager.form_fill(page)
            
            # Отправляем
            if await submit_btn.count() > 0:
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД кликом
                await submit_btn.click()
                await self.delay_manager.click_action(page)
                TerminalFormatter.print_success("✓ Сопроводительное отправлено (page)")
                return True
            
            return False
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка обработки страницы с сопроводительным: {e}")
            return False
