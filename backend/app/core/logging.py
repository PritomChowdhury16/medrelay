import logging
import sys


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    root_logger = logging.getLogger("medrelay")
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
    root_logger.setLevel(level)
    return root_logger


logger = configure_logging()
