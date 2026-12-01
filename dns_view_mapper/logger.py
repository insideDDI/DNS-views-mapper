"""Logging."""

import os
import logging

import structlog


def configure():
    """Enable and configure loggers."""
    app_env = os.getenv("APP_ENV", default="dev")
    log_type = os.getenv("LOG_TYPE", default="").lower()

    # Select logging mode
    if app_env == "dev":
        log_level = logging.DEBUG
        if log_type == "json":
            renderer = structlog.processors.JSONRenderer()
        else:
            renderer = structlog.dev.ConsoleRenderer()
    else:
        log_level = logging.INFO
        renderer = structlog.processors.JSONRenderer()

    # Configure formatter
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.CallsiteParameterAdder(
                {
                    structlog.processors.CallsiteParameter.PATHNAME,
                    structlog.processors.CallsiteParameter.FUNC_NAME,
                    structlog.processors.CallsiteParameter.LINENO,
                }
            ),
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ]
    )

    # Configure handler
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    # Enable root logger
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)

    # Add child loggers
    for logger in logging.root.manager.loggerDict.values():
        if isinstance(logger, logging.Logger):
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)

    # Add local log to text file

    handler = logging.FileHandler("local.log")
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)
