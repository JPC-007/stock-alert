from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

from app.config import get_settings


def get_logger(name: str) -> logging.Logger:
    settings = get_settings()
    os.makedirs(settings.log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")

    file_handler = RotatingFileHandler(
        os.path.join(settings.log_dir, "stock-alert.log"),
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
    )
    file_handler.setFormatter(fmt)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger
