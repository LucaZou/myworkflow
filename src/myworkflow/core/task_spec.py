from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar, Dict, Generic, Optional, Type, TypeVar

from pydantic import BaseModel


class TaskParameters(BaseModel):
    """Base class for task parameter schemas.

    任务参数的基类，统一约束字段结构，避免未声明字段混入。
    """

    model_config = {"extra": "forbid"}


@dataclass
class TaskExecutionResult:
    """Result returned by task executions.

    表示一次任务执行的结果，包括成功状态、消息和返回数据。
    """

    success: bool = True
    message: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskContext:
    """Runtime information passed to tasks.

    任务运行时上下文，向任务传递日志、缓存以及外部集成对象。
    """

    logger: logging.Logger = field(default_factory=lambda: logging.getLogger("myworkflow"))
    metadata: Dict[str, Any] = field(default_factory=dict)
    cache: Dict[str, Any] = field(default_factory=dict)
    llm_client: Optional[Any] = None
    mcp_client: Optional[Any] = None


ParametersT = TypeVar("ParametersT", bound=TaskParameters)


class TaskSpec(ABC, Generic[ParametersT]):
    """Abstract base class describing executable tasks.

    描述一类可执行任务的抽象基类，统一解析参数与运行接口。
    """

    name: ClassVar[str]
    description: ClassVar[str] = ""
    ParametersModel: ClassVar[Type[ParametersT]] = TaskParameters

    def parse_parameters(self, **raw: Any) -> ParametersT:
        return self.ParametersModel(**raw)

    @abstractmethod
    def run(self, context: TaskContext, params: ParametersT) -> TaskExecutionResult:
        """Execute the task and return its result."""

    def __call__(self, context: TaskContext, **raw: Any) -> TaskExecutionResult:
        params = self.parse_parameters(**raw)
        return self.run(context, params)


class CallableTaskSpec(TaskSpec[ParametersT]):
    """Task wrapper turning callables into TaskSpec instances.

    将普通函数包装为 TaskSpec 对象，便于通过注册中心统一管理。
    """

    def __init__(
        self,
        name: str,
        description: str,
        handler: Any,
        parameters_model: Type[ParametersT] | None = None,
    ) -> None:
        self.name = name
        self.description = description
        self._handler = handler
        if parameters_model is not None:
            self.ParametersModel = parameters_model

    def run(self, context: TaskContext, params: ParametersT) -> TaskExecutionResult:
        return self._handler(context, params)
