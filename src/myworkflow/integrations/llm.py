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
        best_match = None
        best_confidence = 0.0
        
        # 常见的中文动词映射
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
            "管理": ["mgmt", "manage"],
            "信息": ["info"],
        }
        
        # 尝试匹配任务名称
        for task in tasks:
            confidence = 0.0
            task_name_lower = task.name.lower()
            
            # 直接匹配任务名
            if task_name_lower in normalized:
                confidence = 0.8
            
            # 匹配任务名的别名（下划线替换为空格）
            alias = task.name.replace("_", " ").lower()
            if alias in normalized:
                confidence = max(confidence, 0.7)
            
            # 匹配中文动词
            for chinese_action, english_actions in action_mappings.items():
                if chinese_action in normalized:
                    for english_action in english_actions:
                        if english_action in task_name_lower:
                            confidence = max(confidence, 0.6)
            
            # 匹配任务描述中的关键词
            description = getattr(task, "description", "").lower()
            if description:
                # 简单的关键词匹配
                common_words = ["echo", "shell", "file", "git", "http", "json", "csv", "text", "system", "process"]
                for word in common_words:
                    if word in normalized and word in description:
                        confidence = max(confidence, 0.4)
            
            if confidence > best_confidence:
                best_confidence = confidence
                best_match = task
        
        if best_match and best_confidence > 0.3:
            # 尝试提取参数
            parameters = self._extract_parameters(text, best_match)
            return IntentPrediction(
                task_name=best_match.name,
                parameters=parameters,
                confidence=best_confidence,
                raw_text=text,
            )
        
        return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=text)
    
    def _extract_parameters(self, text: str, task: TaskSpec) -> Dict[str, object]:
        """从文本中提取任务参数"""
        parameters = {}
        
        # 获取任务的参数模型
        if not hasattr(task, 'ParametersModel') or not task.ParametersModel:
            return parameters
        
        try:
            fields = task.ParametersModel.model_fields
            
            # 针对不同参数类型进行提取
            for field_name, field_info in fields.items():
                if field_name == "text" and task.name == "echo":
                    # 对于echo任务的text参数，提取引号内容或"输出"后的内容
                    import re
                    
                    # 匹配引号内容
                    quote_match = re.search(r'["\']([^"\']+)["\']', text)
                    if quote_match:
                        parameters["text"] = quote_match.group(1)
                        continue
                    
                    # 匹配"输出"、"显示"、"打印"等关键词后的内容
                    output_match = re.search(r'(?:输出|显示|打印|回显)\s*[:：]?\s*(.+)', text)
                    if output_match:
                        parameters["text"] = output_match.group(1).strip()
                        continue
                    
                    # 如果没有特定模式，尝试提取最后的词语
                    words = text.split()
                    if len(words) > 1:
                        parameters["text"] = words[-1]
                
                elif field_name == "url":
                    # 提取URL
                    import re
                    url_pattern = r'https?://[^\s]+'
                    url_match = re.search(url_pattern, text)
                    if url_match:
                        parameters["url"] = url_match.group(0)
                
                elif field_name == "path" or field_name == "destination":
                    # 提取文件路径
                    import re
                    path_match = re.search(r'[./][^\s]*', text)
                    if path_match:
                        parameters[field_name] = path_match.group(0)
        
        except Exception:
            # 如果参数提取失败，返回空字典
            pass
        
        return parameters


class OpenAICompatibleLLMClient(BaseLLMClient):
    """Minimal client for OpenAI-compatible chat completions APIs (e.g. DeepSeek).

    兼容 OpenAI 风格的 Chat Completions 接口，支持配置 base_url 调用 DeepSeek 等服务。
    """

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

    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction:
        # 构建更详细的任务模式，包含参数信息
        task_schema = []
        for task in tasks:
            task_info = {
                "name": task.name,
                "description": getattr(task, "description", ""),
            }
            
            # 添加参数模式信息
            if hasattr(task, 'ParametersModel') and task.ParametersModel:
                try:
                    # 获取参数模型的字段信息
                    fields = task.ParametersModel.model_fields
                    parameters = {}
                    for field_name, field_info in fields.items():
                        parameters[field_name] = {
                            "type": str(field_info.annotation).replace("typing.", ""),
                            "description": field_info.description or "",
                            "required": field_info.is_required(),
                        }
                    task_info["parameters"] = parameters
                except Exception:
                    # 如果获取参数信息失败，继续处理
                    pass
            
            task_schema.append(task_info)
        
        system_prompt = (
            "You are an intent classification assistant for a CLI orchestrator. "
            "Analyze the user instruction and map it to one of the registered tasks. "
            "Return a JSON object with 'task_name', 'parameters', and 'confidence' fields. "
            "If no task matches, set task_name to null. "
            "Pay attention to parameter names and types when extracting values from the instruction. "
            "For example, if a task needs 'text' parameter, extract the relevant text content."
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
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
        }
        if self.supports_response_format:
            payload["response_format"] = {"type": "json_object"}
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
            self.logger.warning("LLM request failed with status %s: %s", exc.response.status_code, exc.response.text)
            return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=str(exc))
        except httpx.HTTPError as exc:
            self.logger.warning("LLM request failed: %s", exc)
            return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=str(exc))

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
            structured = json.loads(content)
        except Exception as exc:  # noqa: BLE001 - structured parsing can fail for multiple reasons
            self.logger.exception("Failed to parse LLM response: %s", data)
            return IntentPrediction(task_name=None, parameters={}, confidence=0.0, raw_text=str(data))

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
    base_url: str,
    logger: Optional[logging.Logger] = None,
) -> BaseLLMClient:
    """Factory that returns an appropriate LLM client.

    根据是否提供 API Key 自动选择 OpenAI 兼容客户端或规则回退逻辑。
    """

    if api_key:
        supports_response_format = "openai.com" in base_url
        if "deepseek" in base_url:
            supports_response_format = False
        return OpenAICompatibleLLMClient(
            api_key=api_key,
            model=model,
            base_url=base_url,
            supports_response_format=supports_response_format,
            logger=logger,
        )
    return RuleBasedLLMClient(logger=logger)
