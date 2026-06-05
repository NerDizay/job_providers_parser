class TerminalFormatter:
    """Форматирование вывода в терминал с цветами"""
    
    # ANSI коды цветов
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    WHITE = "\033[97m"
    RESET = "\033[0m"
    
    @staticmethod
    def print_vacancy_count(count: int) -> None:
        """Вывод количества вакансий с цветовой индикацией"""
        if count > 2000:
            # Красный цвет для большого количества
            print(f"{TerminalFormatter.RED}✅ Найдено вакансий: {count:,}{TerminalFormatter.RESET}")
        else:
            # Зелёный цвет для нормального количества
            print(f"{TerminalFormatter.GREEN}✅ Найдено вакансий: {count:,}{TerminalFormatter.RESET}")
    
    @staticmethod
    def print_success(message: str) -> None:
        """Вывод успешного сообщения"""
        print(f"{TerminalFormatter.GREEN}✅ {message}{TerminalFormatter.RESET}")
    
    @staticmethod
    def print_warning(message: str) -> None:
        """Вывод предупреждения"""
        print(f"{TerminalFormatter.YELLOW}⚠️  {message}{TerminalFormatter.RESET}")
    
    @staticmethod
    def print_error(message: str) -> None:
        """Вывод ошибки"""
        print(f"{TerminalFormatter.RED}❌ {message}{TerminalFormatter.RESET}")
    
    @staticmethod
    def print_info(message: str) -> None:
        """Вывод информации"""
        print(f"{TerminalFormatter.BLUE}ℹ️  {message}{TerminalFormatter.RESET}")
    
    @staticmethod
    def print_progress(current: int, total: int, message: str = "") -> None:
        """Вывод прогресса"""
        percentage = (current / total * 100) if total > 0 else 0
        progress_msg = f"📊 {message} [{current}/{total}] ({percentage:.1f}%)"
        print(f"{TerminalFormatter.BLUE}{progress_msg}{TerminalFormatter.RESET}")
