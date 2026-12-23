import logging
import os
import sys
from logging.handlers import RotatingFileHandler


_HANDLER_MARKER = "_dogbot_handler"


def _is_ours(handler: logging.Handler) -> bool:
    return getattr(handler, _HANDLER_MARKER, False)


def setup_logging(level: str | None = None, log_file: str | None = None) -> logging.Logger:
    """Configure application-wide logging.

    Logs to stdout and, when a file is given (argument or LOG_FILE), to a rotating file too.
    The level comes from the argument or LOG_LEVEL.
    """
    log_level_name = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    numeric_level = getattr(logging, log_level_name, logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Avoid duplicate handlers if setup_logging is called multiple times
    if not any(_is_ours(handler) for handler in root_logger.handlers):
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        setattr(console_handler, _HANDLER_MARKER, True)
        root_logger.addHandler(console_handler)

        file_path = log_file or os.getenv("LOG_FILE")
        if file_path:
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            file_handler = RotatingFileHandler(
                file_path,
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            setattr(file_handler, _HANDLER_MARKER, True)
            root_logger.addHandler(file_handler)

    # Suppress verbose discord.http logs when log level is INFO or higher
    if numeric_level >= logging.INFO:
        logging.getLogger("discord.http").setLevel(logging.WARNING)

    return root_logger
