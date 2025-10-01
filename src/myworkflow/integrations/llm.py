from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

import httpx

from ..core.task_spec import TaskSpec


@dataclass(slots=True)
class LLMMessage:
    """Lightweight representation of a chat message."""

    role: str
    content: str


@dataclass(slots=True)
class ChatRequest:
    """Configuration bundle for chat style model invocations."""

    messages: Sequence[LLMMessage]
    temperature: float = 0.0
    max_output_tokens: Optional[int] = None
    response_format: Optional[Dict[str, Any]] = None
    extra_options: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ChatResponse:
    """Normalized chat response container."""

    message: LLMMessage
    usage: Optional[Dict[str, Any]] = None
    raw: Optional[Dict[str, Any]] = None


@dataclass(slots=True)
class IntentPrediction:
    """Structured representation of an LLM intent prediction."""

    task_name: Optional[str]
    parameters: Dict[str, object]
    confidence: float
    raw_text: str


class LLMIntegrationError(RuntimeError):
    """Raised when the LLM integration fails."""


class BaseLLMClient(ABC):
    """Abstract interface for LLM powered helpers."""

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or logging.getLogger("myworkflow.llm")

    @abstractmethod
    def chat(self, request: ChatRequest) -> ChatResponse:
        """Execute a chat style request and return the model response."""

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        raise NotImplementedError

    def summarize(
        self,
        text: str,
        *,
        instruction: str = "Summarize the following text.",
        temperature: float = 0.2,
    ) -> ChatResponse:
        """Provide a concise summary using the LLM."""

        request = ChatRequest(
            messages=[
                LLMMessage(role="system", content=instruction),
                LLMMessage(role="user", content=text),
            ],
            temperature=temperature,
        )
        return self.chat(request)


class RuleBasedLLMClient(BaseLLMClient):
    """Fallback heuristics when no external LLM is configured."""

    def chat(self, request: ChatRequest) -> ChatResponse:
        # Simply echo the last user message for deterministic behaviour.
        user_messages = [m for m in request.messages if m.role == "user"]
        content = user_messages[-1].content if user_messages else ""
        return ChatResponse(message=LLMMessage(role="assistant", content=content))

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        normalized = text.lower()
        best_match: Optional[TaskSpec] = None
        best_confidence = 0.0

        action_mappings = {
            "执行": ["run", "execute"],
            "运行": ["run", "execute"],
            "输出": ["echo", "print"],
            "显示": ["echo", "show", "display"],
            "打印": ["echo", "print"],
            "回显": ["echo"],
            "列出": ["list"],
            "查看": ["list", "show", "view"],
            "读取": ["read"],
            "写入": ["write"],
            "复制": ["copy"],
            "移动": ["move"],
            "下载": ["download"],
            "请求": ["request", "http"],
            "检查": ["check"],
            "处理": ["process"],
            "管理": ["manage"],
            "信息": ["info"],
        }

        for task in tasks:
            confidence = 0.0
            task_name_lower = task.name.lower()

            if task_name_lower in normalized:
                confidence = 0.8

            alias = task.name.replace("_", " ").lower()
            if alias in normalized:
                confidence = max(confidence, 0.7)

            for zh, actions in action_mappings.items():
                if zh in normalized:
                    if any(action in task_name_lower for action in actions):
                        confidence = max(confidence, 0.6)

            description = getattr(task, "description", "").lower()
            if description:
                for word in ("echo", "shell", "file", "git", "http", "json", "text", "system"):
                    if word in normalized and word in description:
                        confidence = max(confidence, 0.4)

            if confidence > best_confidence:
                best_confidence = confidence
                best_match = task

        if best_match and best_confidence > 0.3:
            parameters = self._extract_parameters(text, best_match)
            return IntentPrediction(
                task_name=best_match.name,
                parameters=parameters,
                confidence=best_confidence,
                raw_text=text,
            )

        return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=text)

    def _extract_parameters(self, text: str, task: TaskSpec) -> Dict[str, object]:
        parameters: Dict[str, object] = {}
        if not hasattr(task, "ParametersModel") or task.ParametersModel is None:
            return parameters

        fields = task.ParametersModel.model_fields
        if "text" in fields:
            parameters["text"] = text
        return parameters


class OpenAICompatibleLLMClient(BaseLLMClient):
    """Minimal client for OpenAI-compatible chat completions APIs."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        base_url: str = "https://api.openai.com/v1",
        supports_response_format: bool = True,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        if not api_key:
            raise ValueError("LLM api_key must be supplied")
        if not base_url:
            raise ValueError("LLM base_url must be supplied")
        super().__init__(logger)
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.supports_response_format = supports_response_format

    def chat(self, request: ChatRequest) -> ChatResponse:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "temperature": request.temperature,
        }
        if request.max_output_tokens is not None:
            payload["max_tokens"] = request.max_output_tokens
        if request.response_format and self.supports_response_format:
            payload["response_format"] = request.response_format
        if request.extra_options:
            payload.update(request.extra_options)

        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMIntegrationError(
                f"LLM request failed with status {exc.response.status_code}: {exc.response.text}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMIntegrationError(f"LLM request failed: {exc}") from exc

        data = response.json()
        message_data = data.get("choices", [{}])[0].get("message", {})
        message = LLMMessage(
            role=message_data.get("role", "assistant"),
            content=message_data.get("content", ""),
        )
        usage = data.get("usage")
        return ChatResponse(message=message, usage=usage, raw=data)

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        task_schema: List[Dict[str, Any]] = []
        for task in tasks:
            info: Dict[str, Any] = {
                "name": task.name,
                "description": getattr(task, "description", ""),
            }
            if hasattr(task, "ParametersModel") and task.ParametersModel is not None:
                parameters: Dict[str, Any] = {}
                for name, field in task.ParametersModel.model_fields.items():
                    parameters[name] = {
                        "type": str(field.annotation).replace("typing.", ""),
                        "description": field.description or "",
                        "required": field.is_required(),
                    }
                info["parameters"] = parameters
            task_schema.append(info)

        system_prompt = (
            "You are an intent classification assistant for a CLI orchestrator. "
            "Analyze the user instruction and map it to one of the registered tasks. "
            "Return a JSON object with 'task_name', 'parameters', and 'confidence' fields. "
            "If no task matches, set task_name to null."
        )
        user_content = json.dumps({"tasks": task_schema, "instruction": text}, ensure_ascii=False)
        response = self.chat(
            ChatRequest(
                messages=[
                    LLMMessage(role="system", content=system_prompt),
                    LLMMessage(role="user", content=user_content),
                ],
                response_format={"type": "json_object"} if self.supports_response_format else None,
            )
        )

        try:
            structured = json.loads(response.message.content)
        except json.JSONDecodeError:
            self.logger.warning("Failed to parse LLM JSON response: %s", response.message.content)
            return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=response.message.content)

        return IntentPrediction(
            task_name=structured.get("task_name"),
            parameters=structured.get("parameters", {}),
            confidence=float(structured.get("confidence", 0.0)),
            raw_text=response.message.content,
        )


def build_llm_client(
    *,
    api_key: Optional[str],
    model: str,
    base_url: str,
    logger: Optional[logging.Logger] = None,
) -> BaseLLMClient:
    """Factory that returns an appropriate LLM client."""

    if api_key:
        supports_response_format = "openai.com" in base_url and "deepseek" not in base_url
        return OpenAICompatibleLLMClient(
            api_key=api_key,
            model=model,
            base_url=base_url,
            supports_response_format=supports_response_format,
            logger=logger,
        )
    return RuleBasedLLMClient(logger=logger)


__all__ = [
    "BaseLLMClient",
    "ChatRequest",
    "ChatResponse",
    "IntentPrediction",
    "LLMIntegrationError",
    "LLMMessage",
    "OpenAICompatibleLLMClient",
    "RuleBasedLLMClient",
    "build_llm_client",
]
