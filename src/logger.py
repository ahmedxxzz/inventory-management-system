"""
Centralized logging utility for IMS V3.

Each application session creates a new timestamped log file in the logs/ folder.
Usage:
    from logger import get_logger
    logger = get_logger(__name__)
    logger.info("Something happened")
    logger.error("Something went wrong", exc_info=True)
"""

import logging
import os
from datetime import datetime

# Directory for log files, relative to project root
_LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(_LOG_DIR, exist_ok=True)

# One log file per session, named with the startup timestamp
_SESSION_TIMESTAMP = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
_LOG_FILE = os.path.join(_LOG_DIR, f"session_{_SESSION_TIMESTAMP}.log")

# Configure root logger once at module-import time
_root_logger = logging.getLogger("IMS")
_root_logger.setLevel(logging.DEBUG)

# File handler — detailed
_file_handler = logging.FileHandler(_LOG_FILE, encoding="utf-8")
_file_handler.setLevel(logging.DEBUG)
_file_formatter = logging.Formatter(
    fmt="%(asctime)s | %(levelname)-8s | %(name)-40s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
_file_handler.setFormatter(_file_formatter)

# Console handler — warnings and above only
_console_handler = logging.StreamHandler()
_console_handler.setLevel(logging.WARNING)
_console_formatter = logging.Formatter(
    fmt="%(levelname)s | %(name)s | %(message)s",
)
_console_handler.setFormatter(_console_formatter)

# Attach handlers (guard against duplicate adds on re-import)
if not _root_logger.handlers:
    _root_logger.addHandler(_file_handler)
    _root_logger.addHandler(_console_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the IMS namespace.

    Args:
        name: Typically ``__name__`` of the calling module.

    Returns:
        A ``logging.Logger`` instance.
    """
    return _root_logger.getChild(name)
