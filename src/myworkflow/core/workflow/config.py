"""Enhanced workflow configuration models with rich metadata support.

支持丰富元数据的增强工作流配置模型。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .definition import WorkflowDefinition, WorkflowStep


class WorkflowStepConfig(BaseModel):
    """Enhanced workflow step configuration with metadata."""
    
    task_name: str = Field(..., description="任务名称")
    next_steps: List[str] = Field(default_factory=list, description="后续步骤列表")
    description: str = Field(default="", description="步骤描述")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="步骤参数")
    condition: Optional[str] = Field(default=None, description="执行条件")
    timeout: Optional[float] = Field(default=None, description="超时时间（秒）")
    retry_count: int = Field(default=0, description="重试次数")


class WorkflowConfig(BaseModel):
    """Enhanced workflow configuration with rich metadata."""
    
    name: str = Field(..., description="工作流名称")
    version: str = Field(default="1.0.0", description="工作流版本")
    description: str = Field(default="", description="工作流描述")
    author: Optional[str] = Field(default=None, description="作者")
    tags: List[str] = Field(default_factory=list, description="标签")
    
    # 工作流执行配置
    entry_step: str = Field(..., description="入口步骤")
    steps: Dict[str, WorkflowStepConfig] = Field(..., description="工作流步骤")
    
    # 全局配置
    timeout: Optional[float] = Field(default=None, description="全局超时时间（秒）")
    environment: Dict[str, str] = Field(default_factory=dict, description="环境变量")
    variables: Dict[str, Any] = Field(default_factory=dict, description="工作流变量")
    
    # 元数据
    created_at: Optional[str] = Field(default=None, description="创建时间")
    updated_at: Optional[str] = Field(default=None, description="更新时间")
    
    def to_workflow_definition(self) -> WorkflowDefinition:
        """Convert to WorkflowDefinition for execution."""
        steps = {}
        for step_name, step_config in self.steps.items():
            steps[step_name] = WorkflowStep(
                task_name=step_config.task_name,
                next_steps=step_config.next_steps
            )
        
        return WorkflowDefinition(
            name=self.name,
            entry_step=self.entry_step,
            steps=steps,
            description=self.description
        )
    
    def get_step_parameters(self) -> Dict[str, Dict[str, Any]]:
        """Extract parameters for each step."""
        return {
            step_name: step_config.parameters
            for step_name, step_config in self.steps.items()
        }


@dataclass
class WorkflowRegistry:
    """Registry for managing workflow configurations."""
    
    workflows: Dict[str, WorkflowConfig] = field(default_factory=dict)
    
    def register(self, config: WorkflowConfig) -> None:
        """Register a workflow configuration."""
        self.workflows[config.name] = config
    
    def get(self, name: str) -> WorkflowConfig:
        """Get workflow configuration by name."""
        if name not in self.workflows:
            raise KeyError(f"Workflow '{name}' not found")
        return self.workflows[name]
    
    def list_workflows(self) -> List[str]:
        """List all registered workflow names."""
        return list(self.workflows.keys())
    
    def load_from_directory(self, directory: Path) -> None:
        """Load all workflow configurations from a directory."""
        if not directory.exists() or not directory.is_dir():
            return
        
        for file_path in directory.glob("*.json"):
            try:
                config = self.load_from_file(file_path)
                self.register(config)
            except Exception as e:
                # Log error but continue loading other files
                print(f"Warning: Failed to load workflow from {file_path}: {e}")
    
    def load_from_file(self, file_path: Path) -> WorkflowConfig:
        """Load workflow configuration from a JSON file."""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Handle legacy format (parameters only)
        if self._is_legacy_format(data):
            config = self._convert_legacy_format(data, file_path.stem)
        else:
            config = WorkflowConfig(**data)
        
        return config
    
    def _is_legacy_format(self, data: Dict[str, Any]) -> bool:
        """Check if the data is in legacy format (parameters only)."""
        # Legacy format has task names as keys with parameters as values
        # New format has 'name', 'steps', etc. as top-level keys
        return 'name' not in data and 'steps' not in data
    
    def _convert_legacy_format(self, data: Dict[str, Any], filename: str) -> WorkflowConfig:
        """Convert legacy format to new WorkflowConfig format."""
        # Extract task names from the legacy format
        task_names = list(data.keys())
        
        # Create steps with sequential execution
        steps = {}
        for i, task_name in enumerate(task_names):
            next_steps = [task_names[i + 1]] if i + 1 < len(task_names) else []
            steps[task_name] = WorkflowStepConfig(
                task_name=task_name,
                next_steps=next_steps,
                parameters=data[task_name],
                description=f"执行 {task_name} 任务"
            )
        
        return WorkflowConfig(
            name=filename.replace('.example', '').replace('-', '_'),
            description=f"从 {filename} 转换的工作流",
            entry_step=task_names[0] if task_names else "",
            steps=steps,
            version="1.0.0"
        )