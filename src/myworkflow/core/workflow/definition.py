from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, TypedDict

from langgraph.graph import END, StateGraph

from ..registry import TaskRegistry
from ..task_spec import TaskContext, TaskExecutionResult


@dataclass(slots=True)
class WorkflowStep:
    """Represents a node in a workflow DAG.

    描述工作流中的单个步骤，关联待执行的任务以及后续步骤。
    """

    task_name: str
    next_steps: List[str] = field(default_factory=list)


@dataclass(slots=True)
class WorkflowDefinition:
    """Static definition of a workflow DAG.

    定义工作流的静态结构，包括所有节点和入口节点信息。
    """

    name: str
    entry_step: str
    steps: Mapping[str, WorkflowStep]
    description: str = ""

    def edges(self) -> Iterable[tuple[str, str]]:
        for step_name, step in self.steps.items():
            for destination in step.next_steps:
                yield (step_name, destination)


class WorkflowState(TypedDict, total=False):
    context: TaskContext
    parameters: Dict[str, Dict[str, Any]]
    results: Dict[str, TaskExecutionResult]
    last_step: str
    last_result: TaskExecutionResult


class WorkflowOrchestrator:
    """Handles the compilation and execution of task workflows via LangGraph.

    通过 LangGraph 负责将工作流定义编译为可执行图并驱动任务运行。
    """

    def __init__(self, registry: TaskRegistry) -> None:
        self.registry = registry

    def compile(self, definition: WorkflowDefinition):
        graph = StateGraph(WorkflowState)

        for step_name, step in definition.steps.items():
            graph.add_node(step_name, self._make_node(step_name, step.task_name))

        graph.set_entry_point(definition.entry_step)

        for source, destination in definition.edges():
            graph.add_edge(source, destination)

        # connect terminal steps to END unless explicitly wired
        terminal_steps = {
            name
            for name, step in definition.steps.items()
            if not step.next_steps
        }
        for terminal_step in terminal_steps:
            graph.add_edge(terminal_step, END)

        return graph.compile()

    def run(
        self,
        definition: WorkflowDefinition,
        *,
        context: TaskContext,
        parameters: Optional[Mapping[str, Dict[str, Any]]] = None,
    ) -> WorkflowState:
        compiled = self.compile(definition)
        payload: WorkflowState = {
            "context": context,
            "parameters": dict(parameters or {}),
        }
        return compiled.invoke(payload)

    def _make_node(self, step_name: str, task_name: str):
        task_spec = self.registry.get(task_name)

        def node(state: WorkflowState) -> WorkflowState:
            context = state["context"]
            # 直接使用步骤名称获取参数
            parameters_dict = state.get("parameters", {})
            raw_params = parameters_dict.get(step_name, {})
            
            # 将之前的任务结果存储到 context.metadata 中，供后续任务使用
            existing_results = state.get("results") or {}
            if not hasattr(context, 'metadata'):
                context.metadata = {}
            context.metadata["task_results"] = existing_results
            
            result = task_spec(context, **raw_params)
            results = dict(existing_results)
            results[step_name] = result
            context.cache[step_name] = result
            
            return {
                "context": context,
                "parameters": state.get("parameters", {}),
                "results": results,
                "last_step": step_name,
                "last_result": result,
            }

        return node
