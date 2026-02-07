"""
Centralized Logging Configuration
统一日志格式、级别、输出位置
"""
import logging
import sys


def setup_logging(debug: bool = False):
    """Configure logging for the entire application.

    Call once during application startup (lifespan).
    All modules using ``logging.getLogger(__name__)`` will inherit this config.
    """
    level = logging.DEBUG if debug else logging.INFO

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler → stdout
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)

    # Root logger
    root = logging.getLogger()
    root.setLevel(level)
    # Avoid duplicate handlers on reload
    if not root.handlers:
        root.addHandler(console)

    # Quiet noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if debug else logging.WARNING
    )
