from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Iterable, Optional

import httpx

from ..core.task_spec import TaskSpec


@dataclass(slots=True)
class IntentPrediction:
    """Structured representation of an LLM intent prediction.

    LLM 解析结果的结构化表示，包含匹配任务、参数以及置信度。
    """

    task_name: Optional[str]
    parameters: Dict[str, object]
    confidence: float
    raw_text: str


class LLMIntegrationError(RuntimeError):
    """Raised when the LLM integration fails.

    当调用 LLM 出现异常时抛出，用于向上层统一报错。
    """


class BaseLLMClient(ABC):
    """Interface for natural-language intent interpretation.

    抽象自然语言意图解析客户端，便于替换不同实现。
    """

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or logging.getLogger("myworkflow.llm")

    @abstractmethod
    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        raise NotImplementedError


class RuleBasedLLMClient(BaseLLMClient):
    """Fallback heuristics when no real LLM is configured.

    当无法使用真实 LLM 时，通过规则匹配提供基础意图解析能力。
    """

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        normalized = text.lower()
        for task in tasks:
            alias = task.name.replace("_", " ")
            if alias in normalized:
                return IntentPrediction(
                    task_name=task.name,
                    parameters={},
                    confidence=0.35,
                    raw_text=text,
                )
        return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=text)


class OpenAILLMClient(BaseLLMClient):
    """Minimal OpenAI Chat Completions client for intent parsing.

    使用 OpenAI Chat Completions API 完成意图解析。
    """

    api_url = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str, model: str, logger: Optional[logging.Logger] = None) -> None:
        if not api_key:
            raise ValueError("OpenAI api_key must be supplied")
        super().__init__(logger)
        self.api_key = api_key
        self.model = model

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        task_schema = [
            {
                "name": task.name,
                "description": getattr(task, "description", ""),
            }
            for task in tasks
        ]
        system_prompt = (
            "You are an intent classification assistant for a CLI orchestrator. "
            "Map the user command to one of the registered tasks or respond with 'null'."
        )
        user_prompt = json.dumps(
            {
                "tasks": task_schema,
                "instruction": text,
            },
            ensure_ascii=False,
        )
        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            response = httpx.post(
                self.api_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMIntegrationError(f"failed to call OpenAI API: {exc}") from exc

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
            structured = json.loads(content)
        except Exception as exc:  # noqa: BLE001 - structured parsing can fail for multiple reasons
            self.logger.exception("Failed to parse LLM response: %s", data)
            raise LLMIntegrationError("unable to parse LLM response") from exc

        prediction = IntentPrediction(
            task_name=structured.get("task_name"),
            parameters=structured.get("parameters", {}),
            confidence=float(structured.get("confidence", 0.0)),
            raw_text=content,
        )
        return prediction


def build_llm_client(
    *,
    api_key: Optional[str],
    model: str,
    logger: Optional[logging.Logger] = None,
) -> BaseLLMClient:
    """Factory that returns an appropriate LLM client.

    根据是否提供 API Key 自动选择 OpenAI 客户端或规则回退逻辑。
    """

    if api_key:
        return OpenAILLMClient(api_key=api_key, model=model, logger=logger)
    return RuleBasedLLMClient(logger=logger)
