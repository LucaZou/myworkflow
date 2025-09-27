from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, List, Optional

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer


@dataclass(slots=True)
class EventSpec:
    """Definition of an automation trigger.

    自动化触发器定义，描述需要监听的路径及递归策略。
    """

    path: Path
    recursive: bool = True


class WorkflowEventHandler(FileSystemEventHandler):
    """Watchdog handler that delegates events to supplied callback.

    基于 Watchdog 的事件处理器，将文件系统事件转发给业务回调。
    """

    def __init__(self, callback: Callable[[FileSystemEvent], None], logger: Optional[logging.Logger] = None) -> None:
        self.callback = callback
        self.logger = logger or logging.getLogger("myworkflow.events")

    def on_any_event(self, event: FileSystemEvent) -> None:
        self.logger.debug("filesystem event: %s", event)
        self.callback(event)


class EventListener:
    """Wraps watchdog observers to trigger callbacks.

    Watchdog 观察者的封装，负责启动、停止事件监听进程。
    """

    def __init__(self, *, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or logging.getLogger("myworkflow.events")
        self._observer = Observer()
        self._running = False

    def start(self, specs: Iterable[EventSpec], callback: Callable[[FileSystemEvent], None]) -> None:
        handler = WorkflowEventHandler(callback, logger=self.logger)
        for spec in specs:
            self.logger.info("watching %s (recursive=%s)", spec.path, spec.recursive)
            self._observer.schedule(handler, str(spec.path), recursive=spec.recursive)
        self._observer.start()
        self._running = True

    def stop(self) -> None:
        if not self._running:
            return
        self._observer.stop()
        self._observer.join(timeout=5.0)
        self._running = False
