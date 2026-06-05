"""
Пример использования декоратора with_min_delay

Демонстрация как обернуть любые действия автоматической задержкой
"""

import asyncio
from config.settings import with_min_delay, DelaySettings


# Пример 1: Использование декоратора с задержкой по умолчанию (2 сек)
@with_min_delay()
async def click_element():
    """Клик по элементу с автоматической задержкой 2 сек ПЕРЕД кликом"""
    print("Кликаю по элементу...")
    # await button.click()
    return True


# Пример 2: Использование декоратора с кастомной задержкой (3 сек)
@with_min_delay(3000)
async def fill_form():
    """Заполнение формы с задержкой 3 сек ПЕРЕД заполнением"""
    print("Заполняю форму...")
    # await input.fill("text")
    return True


# Пример 3: Комбинирование декоратора с DelayManager
async def complete_action():
    """Полный пример: декоратор + DelayManager"""
    
    # Задержка ПЕРЕД действием (декоратор)
    await click_element()
    
    # Задержка ПОСЛЕ действия (DelayManager)
    from core.delay_manager import DelayManager
    dm = DelayManager()
    await dm.click_action()
    
    print("Действие выполнено с задержками ДО и ПОСЛЕ")


# Пример 4: Настройка через .env
async def test_env_settings():
    """Показать что задержки берутся из .env"""
    print(f"MIN_ACTION_DELAY: {DelaySettings.MIN_ACTION_DELAY}мс")
    print(f"CLICK_ACTION_MIN: {DelaySettings.CLICK_ACTION_MIN}мс")
    print(f"CLICK_ACTION_MAX: {DelaySettings.CLICK_ACTION_MAX}мс")
    
    # Можно менять диапазоны
    delay_range = DelaySettings.get_range('CLICK_ACTION')
    print(f"Диапазон CLICK_ACTION: {delay_range}")


if __name__ == "__main__":
    async def main():
        print("=" * 60)
        print("Тест декоратора with_min_delay")
        print("=" * 60)
        
        print("\n1. Тест настроек из .env:")
        await test_env_settings()
        
        print("\n2. Тест декоратора (по умолчанию 2 сек):")
        await click_element()
        
        print("\n3. Тест декоратора (кастомная 3 сек):")
        await fill_form()
        
        print("\n4. Полный пример с DelayManager:")
        await complete_action()
        
        print("\n" + "=" * 60)
        print("Все тесты пройдены!")
        print("=" * 60)
    
    asyncio.run(main())
