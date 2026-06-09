"""Ограничение числа файлов в logs/."""

from pathlib import Path


def prune_files(directory: Path, pattern: str, max_files: int) -> None:
    """Удаляет самые старые файлы, если их больше max_files."""
    if max_files < 0:
        return
    if not directory.exists():
        return

    files = sorted(
        directory.glob(pattern),
        key=lambda path: (path.stat().st_mtime, path.name),
    )
    excess = len(files) - max_files
    if excess <= 0:
        return
    for path in files[:excess]:
        path.unlink(missing_ok=True)


def reserve_slot(directory: Path, pattern: str, max_files: int) -> None:
    """Освобождает место под новый файл (max_files включает создаваемый)."""
    if max_files <= 0:
        return
    prune_files(directory, pattern, max(0, max_files - 1))
