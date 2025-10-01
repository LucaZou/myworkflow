from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters
from ...integrations.llm import (
    BaseLLMClient,
    ChatRequest,
    LLMIntegrationError,
    LLMMessage,
)


class LLMChatParameters(TaskParameters):
    """Parameters for direct LLM chat completion."""

    prompt: str = Field(..., description="用户输入的提示")
    system_prompt: Optional[str] = Field(default=None, description="系统提示，用于约束模型角色")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="采样温度")
    max_output_tokens: Optional[int] = Field(default=None, description="限制模型输出的最大 token 数")
    json_mode: bool = Field(default=False, description="是否要求模型返回 JSON 对象")
    extra_options: Dict[str, Any] = Field(default_factory=dict, description="额外透传给模型的配置")


class LLMSummarizeParameters(TaskParameters):
    """Parameters for quick text summarization."""

    text: str = Field(..., description="需要总结的文本内容")
    instruction: Optional[str] = Field(default=None, description="总结指令，可自定义语言风格")
    temperature: float = Field(default=0.3, ge=0.0, le=2.0, description="采样温度")


def _require_llm(context: TaskContext) -> BaseLLMClient:
    llm = getattr(context, "llm_client", None)
    if llm is None:
        raise LLMIntegrationError("LLM integration is not configured. Set MYWORKFLOW_LLM_API_KEY or configure a fallback.")
    return llm


@global_task_registry.task(
    name="llm.chat",
    description="Send a chat completion request to the configured LLM",
    parameters_model=LLMChatParameters,
)
def llm_chat(context: TaskContext, params: LLMChatParameters) -> TaskExecutionResult:
    llm = _require_llm(context)
    messages = []
    if params.system_prompt:
        messages.append(LLMMessage(role="system", content=params.system_prompt))
    messages.append(LLMMessage(role="user", content=params.prompt))

    request = ChatRequest(
        messages=messages,
        temperature=params.temperature,
        max_output_tokens=params.max_output_tokens,
        response_format={"type": "json_object"} if params.json_mode else None,
        extra_options=params.extra_options,
    )

    try:
        response = llm.chat(request)
    except LLMIntegrationError as exc:
        context.logger.error("LLM chat failed: %s", exc)
        return TaskExecutionResult(success=False, message=str(exc))

    data: Dict[str, Any] = {
        "message": {
            "role": response.message.role,
            "content": response.message.content,
        }
    }
    if response.usage:
        data["usage"] = response.usage
    return TaskExecutionResult(success=True, data=data)


@global_task_registry.task(
    name="llm.summarize",
    description="Summarize text using the configured LLM",
    parameters_model=LLMSummarizeParameters,
)
def llm_summarize(context: TaskContext, params: LLMSummarizeParameters) -> TaskExecutionResult:
    llm = _require_llm(context)
    instruction = params.instruction or "请以简洁的方式总结以下内容。"
    try:
        response = llm.summarize(
            params.text,
            instruction=instruction,
            temperature=params.temperature,
        )
    except LLMIntegrationError as exc:
        context.logger.error("LLM summarization failed: %s", exc)
        return TaskExecutionResult(success=False, message=str(exc))

    return TaskExecutionResult(
        success=True,
        data={
            "summary": response.message.content,
            "usage": response.usage,
        },
    )


__all__ = [
    "llm_chat",
    "llm_summarize",
    "LLMChatParameters",
    "LLMSummarizeParameters",
]
