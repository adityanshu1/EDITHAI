import logging
from logging.handlers import RotatingFileHandler

from edith.config.settings import data_dir


def setup_logging() -> None:
    handler = RotatingFileHandler(
        data_dir() / "edith.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler],
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
