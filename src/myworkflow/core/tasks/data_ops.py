from __future__ import annotations

import csv
import json
import re
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class JsonProcessParameters(TaskParameters):
    """Parameters for JSON data processing."""

    input_data: Optional[Union[str, Dict[str, Any], List[Any]]] = Field(default=None, description="直接输入的JSON数据")
    input_from_task: Optional[str] = Field(default=None, description="从前序任务获取JSON数据")
    input_key: str = Field(default="json", description="从前序任务结果中提取数据的键")
    operation: str = Field(..., description="操作类型: extract, filter, transform, validate")
    json_path: Optional[str] = Field(default=None, description="JSON路径表达式 (如 '$.data[0].name')")
    filter_condition: Optional[Dict[str, Any]] = Field(default=None, description="过滤条件")
    transform_mapping: Optional[Dict[str, str]] = Field(default=None, description="字段映射关系")


@global_task_registry.task(
    name="json_process",
    description="Process JSON data with various operations",
    parameters_model=JsonProcessParameters,
)
def json_process_task(context: TaskContext, params: JsonProcessParameters) -> TaskExecutionResult:
    # 获取输入数据
    if params.input_from_task:
        source_result = context.cache.get(params.input_from_task)
        if not source_result:
            return TaskExecutionResult(
                success=False,
                message=f"No cached result found for task '{params.input_from_task}'",
            )
        input_data = source_result.data.get(params.input_key)
        if input_data is None:
            return TaskExecutionResult(
                success=False,
                message=f"No data found at key '{params.input_key}' in task '{params.input_from_task}'",
            )
    else:
        input_data = params.input_data
    
    if input_data is None:
        return TaskExecutionResult(success=False, message="No input data provided")
    
    # 如果输入是字符串，尝试解析为JSON
    if isinstance(input_data, str):
        try:
            input_data = json.loads(input_data)
        except json.JSONDecodeError as e:
            return TaskExecutionResult(success=False, message=f"Invalid JSON: {str(e)}")
    
    try:
        result_data = input_data
        
        if params.operation == "extract" and params.json_path:
            # 简单的JSON路径提取（支持基本的点号和数组索引）
            result_data = _extract_json_path(input_data, params.json_path)
        
        elif params.operation == "filter" and params.filter_condition:
            if isinstance(input_data, list):
                result_data = [item for item in input_data if _matches_filter(item, params.filter_condition)]
            else:
                result_data = input_data if _matches_filter(input_data, params.filter_condition) else None
        
        elif params.operation == "transform" and params.transform_mapping:
            result_data = _transform_data(input_data, params.transform_mapping)
        
        elif params.operation == "validate":
            # 简单验证：检查是否为有效JSON
            is_valid = isinstance(input_data, (dict, list, str, int, float, bool)) or input_data is None
            result_data = {"valid": is_valid, "data": input_data}
        
        context.logger.info("JSON processing completed: %s", params.operation)
        return TaskExecutionResult(
            success=True,
            data={"result": result_data, "operation": params.operation},
        )
    
    except Exception as e:
        context.logger.error("JSON processing failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"JSON processing failed: {str(e)}",
            data={"error": str(e)},
        )


class CsvProcessParameters(TaskParameters):
    """Parameters for CSV data processing."""

    input_file: Optional[Path] = Field(default=None, description="输入CSV文件路径")
    input_data: Optional[str] = Field(default=None, description="直接输入的CSV数据")
    input_from_task: Optional[str] = Field(default=None, description="从前序任务获取CSV数据")
    input_key: str = Field(default="text", description="从前序任务结果中提取数据的键")
    output_file: Optional[Path] = Field(default=None, description="输出CSV文件路径")
    operation: str = Field(..., description="操作类型: read, write, filter, transform")
    delimiter: str = Field(default=",", description="CSV分隔符")
    has_header: bool = Field(default=True, description="是否包含表头")
    encoding: str = Field(default="utf-8", description="文件编码")
    filter_condition: Optional[Dict[str, Any]] = Field(default=None, description="行过滤条件")
    transform_mapping: Optional[Dict[str, str]] = Field(default=None, description="列映射关系")


@global_task_registry.task(
    name="csv_process",
    description="Process CSV data with various operations",
    parameters_model=CsvProcessParameters,
)
def csv_process_task(context: TaskContext, params: CsvProcessParameters) -> TaskExecutionResult:
    try:
        if params.operation == "read":
            # 读取CSV数据
            if params.input_file:
                with params.input_file.open("r", encoding=params.encoding) as f:
                    csv_content = f.read()
            elif params.input_from_task:
                source_result = context.cache.get(params.input_from_task)
                if not source_result:
                    return TaskExecutionResult(
                        success=False,
                        message=f"No cached result found for task '{params.input_from_task}'",
                    )
                csv_content = source_result.data.get(params.input_key, "")
            else:
                csv_content = params.input_data or ""
            
            # 解析CSV
            reader = csv.DictReader(StringIO(csv_content), delimiter=params.delimiter)
            rows = list(reader)
            
            context.logger.info("Read %d rows from CSV", len(rows))
            return TaskExecutionResult(
                success=True,
                data={"rows": rows, "count": len(rows)},
            )
        
        elif params.operation == "write":
            # 写入CSV数据
            if not params.output_file:
                return TaskExecutionResult(success=False, message="Output file required for write operation")
            
            # 从前序任务获取数据
            if params.input_from_task:
                source_result = context.cache.get(params.input_from_task)
                if not source_result:
                    return TaskExecutionResult(
                        success=False,
                        message=f"No cached result found for task '{params.input_from_task}'",
                    )
                rows = source_result.data.get("rows", [])
            else:
                return TaskExecutionResult(success=False, message="No input data for write operation")
            
            if not rows:
                return TaskExecutionResult(success=False, message="No rows to write")
            
            # 确保输出目录存在
            params.output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # 写入CSV
            with params.output_file.open("w", encoding=params.encoding, newline="") as f:
                if isinstance(rows[0], dict):
                    fieldnames = rows[0].keys()
                    writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=params.delimiter)
                    if params.has_header:
                        writer.writeheader()
                    writer.writerows(rows)
                else:
                    writer = csv.writer(f, delimiter=params.delimiter)
                    writer.writerows(rows)
            
            context.logger.info("Wrote %d rows to CSV file: %s", len(rows), params.output_file)
            return TaskExecutionResult(
                success=True,
                data={"output_file": str(params.output_file), "count": len(rows)},
            )
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported operation: {params.operation}")
    
    except Exception as e:
        context.logger.error("CSV processing failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"CSV processing failed: {str(e)}",
            data={"error": str(e)},
        )


class TextProcessParameters(TaskParameters):
    """Parameters for text processing operations."""

    input_text: Optional[str] = Field(default=None, description="直接输入的文本")
    input_from_task: Optional[str] = Field(default=None, description="从前序任务获取文本")
    input_key: str = Field(default="text", description="从前序任务结果中提取文本的键")
    operation: str = Field(..., description="操作类型: regex_find, regex_replace, split, join, format")
    pattern: Optional[str] = Field(default=None, description="正则表达式模式")
    replacement: Optional[str] = Field(default=None, description="替换文本")
    separator: Optional[str] = Field(default=None, description="分割或连接的分隔符")
    format_template: Optional[str] = Field(default=None, description="格式化模板")
    format_data: Optional[Dict[str, Any]] = Field(default=None, description="格式化数据")


@global_task_registry.task(
    name="text_process",
    description="Process text with various operations",
    parameters_model=TextProcessParameters,
)
def text_process_task(context: TaskContext, params: TextProcessParameters) -> TaskExecutionResult:
    # 获取输入文本
    if params.input_from_task:
        source_result = context.cache.get(params.input_from_task)
        if not source_result:
            return TaskExecutionResult(
                success=False,
                message=f"No cached result found for task '{params.input_from_task}'",
            )
        input_text = source_result.data.get(params.input_key, "")
    else:
        input_text = params.input_text or ""
    
    try:
        if params.operation == "regex_find":
            if not params.pattern:
                return TaskExecutionResult(success=False, message="Pattern required for regex_find")
            matches = re.findall(params.pattern, input_text)
            return TaskExecutionResult(
                success=True,
                data={"matches": matches, "count": len(matches)},
            )
        
        elif params.operation == "regex_replace":
            if not params.pattern or params.replacement is None:
                return TaskExecutionResult(success=False, message="Pattern and replacement required for regex_replace")
            result_text = re.sub(params.pattern, params.replacement, input_text)
            return TaskExecutionResult(
                success=True,
                data={"result": result_text, "original": input_text},
            )
        
        elif params.operation == "split":
            separator = params.separator or "\n"
            parts = input_text.split(separator)
            return TaskExecutionResult(
                success=True,
                data={"parts": parts, "count": len(parts)},
            )
        
        elif params.operation == "join":
            if params.input_from_task:
                # 假设输入是字符串列表
                source_result = context.cache.get(params.input_from_task)
                if source_result and "parts" in source_result.data:
                    parts = source_result.data["parts"]
                    separator = params.separator or ""
                    result_text = separator.join(parts)
                    return TaskExecutionResult(
                        success=True,
                        data={"result": result_text},
                    )
            return TaskExecutionResult(success=False, message="No parts to join")
        
        elif params.operation == "format":
            if not params.format_template:
                return TaskExecutionResult(success=False, message="Format template required")
            format_data = params.format_data or {}
            result_text = params.format_template.format(**format_data)
            return TaskExecutionResult(
                success=True,
                data={"result": result_text, "template": params.format_template},
            )
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported operation: {params.operation}")
    
    except Exception as e:
        context.logger.error("Text processing failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"Text processing failed: {str(e)}",
            data={"error": str(e)},
        )


# 辅助函数
def _extract_json_path(data: Any, path: str) -> Any:
    """简单的JSON路径提取实现"""
    if path.startswith("$."):
        path = path[2:]
    
    parts = path.split(".")
    current = data
    
    for part in parts:
        if "[" in part and "]" in part:
            # 处理数组索引
            key, index_part = part.split("[", 1)
            index = int(index_part.rstrip("]"))
            if key:
                current = current[key]
            current = current[index]
        else:
            current = current[part]
    
    return current


def _matches_filter(item: Any, condition: Dict[str, Any]) -> bool:
    """检查项目是否匹配过滤条件"""
    if not isinstance(item, dict):
        return False
    
    for key, expected_value in condition.items():
        if key not in item or item[key] != expected_value:
            return False
    return True


def _transform_data(data: Any, mapping: Dict[str, str]) -> Any:
    """根据映射关系转换数据"""
    if isinstance(data, dict):
        return {mapping.get(k, k): v for k, v in data.items()}
    elif isinstance(data, list):
        return [_transform_data(item, mapping) for item in data]
    else:
        return data