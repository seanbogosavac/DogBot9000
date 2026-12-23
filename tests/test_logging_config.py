import logging

import pytest

from dogbot.logging_config import _is_ours, setup_logging


def ours(root):
    # pytest installs its own capture handlers on the root logger
    return [handler for handler in root.handlers if _is_ours(handler)]


@pytest.fixture(autouse=True)
def clean_root_logger(monkeypatch):
    # The docker image sets LOG_FILE and LOG_LEVEL: the tests must not depend on them
    monkeypatch.delenv("LOG_FILE", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield root
    for handler in ours(root):
        handler.close()
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)


def test_logs_to_stdout_only_by_default(monkeypatch, clean_root_logger):
    monkeypatch.delenv("LOG_FILE", raising=False)
    setup_logging()
    assert len(ours(clean_root_logger)) == 1


def test_the_level_comes_from_the_environment(monkeypatch, clean_root_logger):
    monkeypatch.setenv("LOG_LEVEL", "debug")
    setup_logging()
    assert clean_root_logger.level == logging.DEBUG


def test_an_unknown_level_falls_back_to_info(clean_root_logger):
    setup_logging(level="nonsense")
    assert clean_root_logger.level == logging.INFO


def test_a_log_file_is_written_and_its_folder_created(tmp_path, clean_root_logger):
    log_file = tmp_path / "logs" / "log.txt"
    setup_logging(log_file=str(log_file))
    logging.getLogger("test").info("hello file")
    for handler in ours(clean_root_logger):
        handler.flush()
    assert "hello file" in log_file.read_text()


def test_calling_it_twice_does_not_duplicate_handlers(clean_root_logger):
    setup_logging()
    setup_logging()
    assert len(ours(clean_root_logger)) == 1
