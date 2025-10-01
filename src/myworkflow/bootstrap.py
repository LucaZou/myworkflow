from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, Optional

# Ensure built-in tasks are registered early
from .core import (
    specialized_tasks,  # noqa: F401
    tasks,  # noqa: F401
)
from .core.config import Settings
from .core.config.paths import get_workflow_directory
from .core.logging import configure_logging
from .core.registry import TaskRegistry, global_task_registry
from .core.task_spec import TaskContext
from .core.workflow import WorkflowDefinition, WorkflowOrchestrator, WorkflowStep
from .core.workflow.config import WorkflowRegistry
from .integrations.llm import BaseLLMClient, IntentPrediction, build_llm_client
from .integrations.mcp import MCPIntegrationError, MCPToolRunner


@dataclass(slots=True)
class Bootstrapper:
    """Builds and wires core components for the CLI application.

    负责装配 CLI 应用需要的核心组件，包括任务注册、工作流编排、
    LLM 与 MCP 集成等，确保运行环境准备就绪。
    """

    settings: Settings
    registry: TaskRegistry
    orchestrator: WorkflowOrchestrator
    workflow_registry: WorkflowRegistry
    llm_client: BaseLLMClient
    mcp_runner: Optional[MCPToolRunner]

    @classmethod
    def create(cls, settings: Optional[Settings] = None) -> "Bootstrapper":
        settings = settings or Settings.from_env()
        configure_logging()
        logger = logging.getLogger("myworkflow.bootstrap")

        registry = global_task_registry
        orchestrator = WorkflowOrchestrator(registry)
        
        # Initialize workflow registry and load workflows from directory
        workflow_registry = WorkflowRegistry()
        workflow_dir = get_workflow_directory()
        if workflow_dir.exists():
            workflow_registry.load_from_directory(workflow_dir)
            logger.info(f"Loaded {len(workflow_registry.workflows)} workflows from {workflow_dir}")
        
        llm_client = build_llm_client(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            base_url=settings.llm_base_url,
            logger=logger,
        )
        try:
            if settings.mcp_config_path:
                mcp_runner = MCPToolRunner(
                    logger=logger,
                    config_path=settings.mcp_config_path,
                )
                servers = list(mcp_runner.list_servers())
                if servers:
                    logger.info("MCP integration enabled with servers: %s", ", ".join(servers))
                else:
                    logger.warning("MCP integration initialized but no servers defined in config")
            else:
                mcp_runner = None
                logger.debug("MCP integration disabled: no config path provided")
        except MCPIntegrationError as exc:
            mcp_runner = None
            logger.warning("MCP integration not available: %s", exc)

        return cls(
            settings=settings,
            registry=registry,
            orchestrator=orchestrator,
            workflow_registry=workflow_registry,
            llm_client=llm_client,
            mcp_runner=mcp_runner,
        )

    def build_context(self) -> TaskContext:
        """Create a task context pre-populated with integrations.

        构建任务执行上下文，注入日志记录器以及 LLM / MCP 客户端。
        """

        context = TaskContext(logger=logging.getLogger("myworkflow.tasks"))
        context.llm_client = self.llm_client
        context.mcp_client = self.mcp_runner
        return context

    def interpret_intent(self, instruction: str) -> IntentPrediction:
        """Delegate natural-language instructions to the LLM client.

        将自然语言指令交给 LLM 客户端解析，并返回意图预测。
        """

        return self.llm_client.predict_intent(instruction, self.registry.tasks())

    def run_workflow(
        self,
        steps: Dict[str, WorkflowStep],
        *,
        entry: str,
        parameters: Optional[Dict[str, Dict[str, object]]] = None,
    ) -> Dict[str, object]:
        """Execute an ad-hoc workflow assembled from steps.

        按照给定步骤执行一次临时工作流，返回聚合的任务结果。
        """

        definition = WorkflowDefinition(
            name="ad-hoc",
            entry_step=entry,
            steps=steps,
        )
        result_state = self.orchestrator.run(
            definition,
            context=self.build_context(),
            parameters=parameters,
        )
        return {
            "results": result_state.get("results", {}),
            "last_result": result_state.get("last_result"),
        }

    def run_workflow_by_name(self, name: str) -> Dict[str, object]:
        """Execute a workflow by its registered name.

        根据注册的工作流名称执行工作流。
        """
        config = self.workflow_registry.get(name)
        definition = config.to_workflow_definition()
        parameters = config.get_step_parameters()
        
        result_state = self.orchestrator.run(
            definition,
            context=self.build_context(),
            parameters=parameters,
        )
        return {
            "results": result_state.get("results", {}),
            "last_result": result_state.get("last_result"),
        }


def bootstrap(settings: Optional[Settings] = None) -> Bootstrapper:
    """Bootstrap helper function providing default wiring.

    提供默认的启动入口，便于从 CLI 或脚本快速获得装配好的实例。
    """

    return Bootstrapper.create(settings)
