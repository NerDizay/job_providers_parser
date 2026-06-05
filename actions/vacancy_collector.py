import re
import json
import random
from dataclasses import dataclass
from typing import List
from pathlib import Path
from playwright.async_api import Page

from actions.base import BaseAction, ActionResult
from core.redis_client import RedisClient
from config.settings import ConfigManager, DelaySettings
from utils.formatters import TerminalFormatter
from utils.anti_detect import random_delay
from schemas.vacancy import VacancySchema
from core.selectors import SearchPageSelectors
from core.retry_handler import retry
from core.delay_manager import DelayManager
from core.error_handler import ParsingError, SelectorError
from core.captcha_checker import is_captcha_present


@dataclass
class VacancyCollectionResult:
    """Результат сбора вакансий"""
    success: bool
    vacancies_count: int = 0  # Общее количество найденных
    collected_count: int = 0  # Количество собранных
    vacancy_ids: List[str] = None
    error: str = None


class VacancyCollectorAction(BaseAction):
    """Действие 3: Сбор вакансий со страницы поиска"""
    
    def __init__(
        self,
        redis_client: RedisClient,
        config: ConfigManager,
        delay_manager: DelayManager = None
    ):
        """
        Инициализация сборщика вакансий
        
        Args:
            redis_client: Redis клиент
            config: Менеджер конфигурации
            delay_manager: Менеджер задержек
        """
        self.redis = redis_client
        self.config = config
        self.delay_manager = delay_manager or DelayManager()
        self.config.ensure_data_dir()  # Создаём папку data если нет
    
    @property
    def VACANCIES_PER_PAGE(self) -> int:
        """Вакансий на странице"""
        return 50
    
    @property
    def MAX_PAGES(self) -> int:
        """Максимальное количество страниц из конфига"""
        return self.config.max_pages
    
    async def execute(self, page: Page) -> VacancyCollectionResult:
        """Выполнение сбора вакансий"""
        try:
            # Шаг 1: Подсчёт общего количества вакансий
            total_count = await self._get_vacancies_count(page)
            
            if total_count == 0:
                TerminalFormatter.print_warning("Вакансии не найдены")
                return VacancyCollectionResult(success=False, vacancies_count=0)
            
            # Расчёт количества страниц для парсинга
            pages_to_parse = min(self.MAX_PAGES, (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE)
            TerminalFormatter.print_info(f"\nБудет спарсено: {pages_to_parse} стр. из {total_count} вакансий (MAX_PAGES={self.MAX_PAGES})")
            TerminalFormatter.print_info(f"~{self.VACANCIES_PER_PAGE} вакансий на страницу")
            
            # Шаг 2: Постраничный парсинг вакансий
            vacancies = await self._parse_vacancies_pages(page, total_count)
            
            # Шаг 3: Сохранение в JSON файл
            await self._save_to_json(vacancies)
            
            # Шаг 4: Сохранение статистики в Redis
            stats = {
                "total_found": total_count,
                "collected": len(vacancies),
                "pages_parsed": min(self.MAX_PAGES, (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE),
            }
            await self.redis.set("scenario1:stats", json.dumps(stats))
            
            TerminalFormatter.print_success(f"Собрано вакансий: {len(vacancies)} из {total_count}")
            TerminalFormatter.print_success(f"Данные сохранены в {self.config.data_dir / 'vacancies.json'}")
            
            return VacancyCollectionResult(
                success=True,
                vacancies_count=total_count,
                collected_count=len(vacancies),
                vacancy_ids=[v.id for v in vacancies]
            )
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка сбора вакансий: {e}")
            return VacancyCollectionResult(success=False, error=str(e))
    
    async def _get_vacancies_count(self, page: Page) -> int:
        """Извлечение количества найденных вакансий"""
        try:
            # Поиск заголовка h1[data-qa="title"]
            title_locator = page.locator(SearchPageSelectors.TITLE_H1).first
            timeout = random.randint(*DelaySettings.get_range('WAIT_FOR_ELEMENT'))
            await title_locator.wait_for(state='visible', timeout=timeout)
            title_text = await title_locator.text_content()
            
            # Парсинг числа из текста "Найдено 2 565 вакансий «python»" или "Найдена 2 453 вакансия" или "Найдено 1 201 вакансия"
            match = re.search(r'Найден[ао]? ([\d\s]+) ваканси', title_text)
            if match:
                # Удаление всех видов пробелов
                count_str = match.group(1).replace(' ', '').replace('\xa0', '').replace('\u2009', '')
                count = int(count_str)
                
                # Вывод с цветовой индикацией
                TerminalFormatter.print_vacancy_count(count)
                
                return count
            else:
                TerminalFormatter.print_warning(f"Не удалось распарсить количество: {title_text}")
                return 0
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка получения количества вакансий: {e}")
            raise SelectorError(f"Не удалось найти заголовок с количеством вакансий: {e}")
    
    async def _parse_vacancies_pages(self, page: Page, total_count: int) -> List[VacancySchema]:
        """Постраничный парсинг вакансий"""
        vacancies = []
        pages_to_parse = min(self.MAX_PAGES, (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE)
        
        TerminalFormatter.print_info(f"Начинаю парсинг {pages_to_parse} страниц...")
        
        for page_num in range(1, pages_to_parse + 1):
            # Парсинг текущей страницы
            vacancies_on_page = await self._parse_vacancy_list(page)
            vacancies.extend(vacancies_on_page)
            
            TerminalFormatter.print_progress(page_num, pages_to_parse, f"Страница {page_num}")
            TerminalFormatter.print_info(f"  Добавлено новых вакансий: {len(vacancies_on_page)}")
            TerminalFormatter.print_info(f"  Всего собрано: {len(vacancies)}")
            
            # Проверка на капчу после парсинга страницы
            if await is_captcha_present(page):
                TerminalFormatter.print_error("❌ Капча обнаружена во время парсинга!")
                TerminalFormatter.print_info("⏸️  ОЖИДАНИЕ: Реши капчу вручную в браузере...")
                TerminalFormatter.print_info("💡  Затем нажми Enter в терминале для продолжения")
                
                input("Нажми Enter когда капча решена...")
                
                if await is_captcha_present(page):
                    TerminalFormatter.print_error("❌ Капча не решена, останавливаю парсинг")
                    break
                
                TerminalFormatter.print_success("✅ Капча решена, продолжаю парсинг...")
            
            # Переход на следующую страницу (без интерактивных пауз)
            if page_num < pages_to_parse:
                # Переход на следующую страницу
                await self._go_to_next_page(page, page_num)
                
                # Анти-детект: случайная задержка между страницами
                await self.delay_manager.between_pages(page)
        
        return vacancies
    
    async def _parse_vacancy_list(self, page: Page) -> List[VacancySchema]:
        """Парсинг списка вакансий на текущей странице"""
        vacancies = []
        
        try:
            # Поиск всех карточек вакансий
            vacancy_cards = await page.locator(SearchPageSelectors.VACANCY_CARD).all()
            
            TerminalFormatter.print_info(f"  Найдено вакансий на странице: {len(vacancy_cards)}")
            
            for card in vacancy_cards:
                try:
                    # Извлечение ID вакансии из ссылки
                    title_link = card.locator(SearchPageSelectors.VACANCY_TITLE)
                    
                    if await title_link.count() > 0:
                        link = await title_link.get_attribute('href')
                        
                        if link:
                            # URL формата: /vacancy/12345678
                            match = re.search(r'/vacancy/(\d+)', link)
                            if match:
                                vacancy_id = match.group(1)
                                
                                # Проверяем, есть ли уже вакансия в Redis
                                exists = await self.redis.get(f"vacancy:{vacancy_id}")
                                
                                if exists:
                                    # Вакансия уже есть, пропускаем
                                    continue
                                
                                # Парсим данные вакансии
                                title = await self._safe_get_text(card, SearchPageSelectors.VACANCY_TITLE)
                                
                                # Получаем весь текст карточки и парсим из него
                                full_text = await card.text_content()
                                
                                # Извлекаем company и salary из текста
                                company = ""
                                salary = ""
                                
                                # Пробуем найти зарплату
                                salary_match = re.search(r'(от [\d ]+ руб\.|до [\d ]+ руб\.|[\d ]+ – [\d ]+ руб\.)', full_text)
                                if salary_match:
                                    salary = salary_match.group(1)
                                
                                # Company - это текст до города (Москва, Санкт-Петербург и тд)
                                # Упрощённо: берём первую строку после title
                                lines = full_text.split('\n')
                                if len(lines) > 1:
                                    company = lines[1].strip()
                                
                                # Ищем кнопку "Откликнуться" в карточке
                                response_button_id = await self._get_response_button_id(card)
                                
                                # Описание (пока пустое, будет на странице вакансии)
                                description = ""
                                
                                # Создаём объект вакансии
                                vacancy = VacancySchema(
                                    id=vacancy_id,
                                    title=title,
                                    company=company,
                                    salary=salary,
                                    description=description,
                                    response_button_id=response_button_id,
                                    url=f"https://hh.ru/vacancy/{vacancy_id}"
                                )
                                
                                vacancies.append(vacancy)
                                
                                # Сохранение в Redis
                                await self.redis.set(
                                    f"vacancy:{vacancy_id}",
                                    vacancy.model_dump_json(),
                                    ttl=3600
                                )
                                await self.redis.sadd("vacancies:ids", vacancy_id, ttl=3600)
                
                except Exception as e:
                    # Пропускаем ошибки парсинга отдельной карточки
                    continue
        
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка парсинга страницы: {e}")
        
        return vacancies
    
    async def _go_to_next_page(self, page: Page, current_page: int) -> None:
        """Переход на следующую страницу пагинации"""
        try:
            # Ищем ссылку на следующую страницу по атрибуту href с page=N
            next_page_number = current_page  # current_page начинается с 1, а в URL page=1 это вторая страница
            
            # Селектор для ссылки на следующую страницу - используем точное совпадение
            # &page=N& или ?page=N& чтобы избежать page=39 при поиске page=3
            next_button = page.locator(
                f'{SearchPageSelectors.PAGE_BUTTON}[href*="{SearchPageSelectors.PAGE_BUTTON_HREF_PATTERN.format(page=next_page_number)}"]'
            )
            
            # Если не нашли с &, пробуем с ?page=N& (первая страница после параметра)
            if await next_button.count() == 0:
                next_button = page.locator(
                    f'{SearchPageSelectors.PAGE_BUTTON}[href*="{SearchPageSelectors.PAGE_BUTTON_HREF_PATTERN_START.format(page=next_page_number)}"]'
                )
            
            if await next_button.count() > 0:
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД кликом
                await next_button.first.click()
                await self.delay_manager.short_pause(page)
            else:
                TerminalFormatter.print_warning(f"Кнопка страницы {next_page_number + 1} не найдена")
        
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка перехода на следующую страницу: {e}")
    
    async def _safe_get_text(self, card, selector: str) -> str:
        """Безопасное получение текста из элемента"""
        try:
            element = card.locator(selector)
            if await element.count() > 0:
                return await element.text_content()
            return ""
        except Exception:
            return ""
    
    async def _get_response_button_id(self, card) -> str:
        """
        Поиск кнопки 'Откликнуться' в карточке вакансии
        Кнопка - это ссылка формата: /applicant/vacancy_response?vacancyId=...&employerId=...
        
        Args:
            card: Элемент карточки вакансии
            
        Returns:
            Полный URL кнопки отклика или пустая строка
        """
        try:
            # Ищем ссылку с текстом "Откликнуться"
            response_link = card.locator('a:has-text("Откликнуться")').first
            
            if await response_link.count() == 0:
                return ""
            
            # Получаем href
            href = await response_link.get_attribute('href')
            
            if not href:
                return ""
            
            # Если URL относительный (начинается с /), добавляем домен
            if href.startswith('/'):
                return f"https://hh.ru{href}"
            
            # Если уже полный URL, возвращаем как есть
            return href
            
        except Exception as e:
            return ""
    
    async def _save_to_json(self, vacancies: List[VacancySchema]) -> None:
        """Сохранение вакансий в JSON файл"""
        # Конвертируем в список dict
        vacancies_data = [v.model_dump() for v in vacancies]
        
        # Сохраняем в файл
        output_file = self.config.data_dir / "vacancies.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(vacancies_data, f, ensure_ascii=False, indent=2)
        
        TerminalFormatter.print_success(f"Сохранено {len(vacancies)} вакансий в {output_file}")
    

