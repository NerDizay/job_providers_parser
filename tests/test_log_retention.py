"""Тесты ротации файлов в logs/."""

import os
import time
from pathlib import Path

from parser.log_retention import prune_files, reserve_slot


def test_prune_files_keeps_newest(tmp_path: Path) -> None:
    first = tmp_path / "run_1.log"
    second = tmp_path / "run_2.log"
    third = tmp_path / "run_3.log"
    now = time.time()
    for path, age in ((first, 300), (second, 200), (third, 100)):
        path.write_text("x", encoding="utf-8")
        os.utime(path, (now - age, now - age))

    prune_files(tmp_path, "run_*.log", 2)

    assert not first.exists()
    assert second.exists()
    assert third.exists()


def test_reserve_slot_for_single_har(tmp_path: Path) -> None:
    existing = tmp_path / "session_old.har"
    existing.write_text("old", encoding="utf-8")

    reserve_slot(tmp_path, "*.har", 1)

    assert not existing.exists()
