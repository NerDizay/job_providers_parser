"""Проверка дополнительных вопросов от работодателя"""

from playwright.async_api import Page
from core.selectors import VacancyPageSelectors
from utils.formatters import TerminalFormatter


class QuestionChecker:
    """Проверка наличия дополнительных вопросов"""
    
    async def has_additional_questions(self, page: Page) -> bool:
        """
        Проверка наличия формы с дополнительными вопросами от работодателя
        
        Args:
            page: Текущая страница
        
        Returns:
            True если найдена форма с дополнительными вопросами
        """
        try:
            # Проверяем наличие текста о дополнительных вопросах
            for indicator in VacancyPageSelectors.ADDITIONAL_QUESTIONS_TEXT:
                elements = page.locator(indicator)
                if await elements.count() > 0:
                    return True
            
            # Считаем все поля ввода в форме (кроме сопроводительного)
            all_inputs = page.locator(VacancyPageSelectors.QUESTION_INPUTS)
            
            # Считаем label с словом "вопрос"
            question_labels = page.locator(VacancyPageSelectors.QUESTION_LABELS)
            
            # Если есть дополнительные поля ввода ИЛИ label с "вопрос"
            if await question_labels.count() > 0:
                return True
            
            # Если есть больше одного поля ввода (одно - сопроводительное, остальные - вопросы)
            if await all_inputs.count() > 1:
                return True
            
            return False
        
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка проверки дополнительных вопросов: {e}")
            return False
