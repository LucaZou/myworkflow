from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, Iterator, Optional, Type

from .task_spec import CallableTaskSpec, TaskParameters, TaskSpec


class TaskRegistry:
    """In-memory registry that keeps track of available tasks.

    内存级任务注册中心，集中记录所有可执行任务，便于查询与调度。
    """

    def __init__(self) -> None:
        self._tasks: Dict[str, TaskSpec[Any]] = {}

    def register(self, task_spec: TaskSpec[Any]) -> TaskSpec[Any]:
        if task_spec.name in self._tasks:
            raise ValueError(f"task '{task_spec.name}' already registered")
        self._tasks[task_spec.name] = task_spec
        return task_spec

    def task(
        self,
        name: str,
        *,
        description: str,
        parameters_model: Type[TaskParameters] | None = None,
    ) -> Callable[[Callable[..., Any]], TaskSpec[Any]]:
        """Decorator that registers a function as a TaskSpec.

        将普通函数注册为 TaskSpec，支持声明式地扩展任务列表。
        """

        def decorator(func: Callable[..., Any]) -> TaskSpec[Any]:
            spec = CallableTaskSpec(
                name=name,
                description=description,
                handler=func,
                parameters_model=parameters_model,
            )
            self.register(spec)
            return spec

        return decorator

    def get(self, name: str) -> TaskSpec[Any]:
        try:
            return self._tasks[name]
        except KeyError as exc:
            raise KeyError(f"task '{name}' is not registered") from exc

    def tasks(self) -> Iterable[TaskSpec[Any]]:
        return self._tasks.values()

    def __contains__(self, item: str) -> bool:
        return item in self._tasks

    def __iter__(self) -> Iterator[TaskSpec[Any]]:
        yield from self._tasks.values()


global_task_registry = TaskRegistry()
