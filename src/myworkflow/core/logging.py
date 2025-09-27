from __future__ import annotations

import logging
from logging import Formatter, Handler, LogRecord


DEFAULT_LOG_FORMAT = "[%(asctime)s] %(levelname)s %(name)s: %(message)s"


def configure_logging(level: int = logging.INFO) -> None:
    """Configure application wide logging.

    初始化应用日志配置，确保 CLI 与核心模块共享统一的日志输出。
    """

    root_logger = logging.getLogger("myworkflow")
    if root_logger.handlers:
        root_logger.setLevel(level)
        return

    handler: Handler = logging.StreamHandler()
    handler.setFormatter(Formatter(DEFAULT_LOG_FORMAT))
    root_logger.addHandler(handler)
    root_logger.setLevel(level)


class TyperLogHandler(logging.Handler):
    """Logging handler that keeps CLI output tidy.

    在 Typer CLI 中保持日志输出整洁，便于用户阅读命令行反馈。
    """

    def emit(self, record: LogRecord) -> None:
        message = self.format(record)
        print(message)
