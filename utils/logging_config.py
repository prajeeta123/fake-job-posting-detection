"""Application logging configuration without credentials or private record fields."""

import logging
import os
import sys
from pathlib import Path


DEFAULT_LOG_LEVEL = "INFO"


def configure_application_logging():
    level_name = os.getenv("SCAMLENS_LOG_LEVEL", DEFAULT_LOG_LEVEL).upper()
    level = getattr(logging, level_name, logging.INFO)
    if level_name not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
        level = logging.INFO

    root = logging.getLogger("scamlens")
    root.setLevel(level)
    root.propagate = False

    if not any(getattr(handler, "_scamlens_handler", False) for handler in root.handlers):
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        handler._scamlens_handler = True
        root.addHandler(handler)

    log_directory = os.getenv("SCAMLENS_LOG_DIR", "").strip()
    if log_directory:
        try:
            directory = Path(log_directory).expanduser()
            directory.mkdir(parents=True, exist_ok=True)
            file_path = directory / "scamlens.log"
            if not any(getattr(handler, "_scamlens_file_handler", False) for handler in root.handlers):
                file_handler = logging.FileHandler(file_path, encoding="utf-8")
                file_handler.setFormatter(formatter)
                file_handler._scamlens_file_handler = True
                root.addHandler(file_handler)
        except OSError:
            root.warning("File logging could not be initialized; continuing with console logging.")

    return logging.getLogger("scamlens.app")
