from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Union

import psutil
from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class EnvironmentVariableParameters(TaskParameters):
    """Parameters for environment variable operations."""

    operation: str = Field(..., description="操作类型: get, set, unset, list")
    name: Optional[str] = Field(default=None, description="环境变量名称")
    value: Optional[str] = Field(default=None, description="环境变量值")
    default_value: Optional[str] = Field(default=None, description="获取时的默认值")
    prefix: Optional[str] = Field(default=None, description="列出时的前缀过滤")


@global_task_registry.task(
    name="env_var",
    description="Manage environment variables",
    parameters_model=EnvironmentVariableParameters,
)
def env_var_task(context: TaskContext, params: EnvironmentVariableParameters) -> TaskExecutionResult:
    try:
        if params.operation == "get":
            if not params.name:
                return TaskExecutionResult(success=False, message="Variable name required for get operation")
            
            value = os.environ.get(params.name, params.default_value)
            context.logger.info("Got environment variable %s", params.name)
            return TaskExecutionResult(
                success=True,
                data={"name": params.name, "value": value, "exists": params.name in os.environ},
            )
        
        elif params.operation == "set":
            if not params.name or params.value is None:
                return TaskExecutionResult(success=False, message="Variable name and value required for set operation")
            
            os.environ[params.name] = params.value
            context.logger.info("Set environment variable %s", params.name)
            return TaskExecutionResult(
                success=True,
                data={"name": params.name, "value": params.value},
            )
        
        elif params.operation == "unset":
            if not params.name:
                return TaskExecutionResult(success=False, message="Variable name required for unset operation")
            
            if params.name in os.environ:
                del os.environ[params.name]
                context.logger.info("Unset environment variable %s", params.name)
                return TaskExecutionResult(
                    success=True,
                    data={"name": params.name, "unset": True},
                )
            else:
                return TaskExecutionResult(
                    success=True,
                    data={"name": params.name, "unset": False, "message": "Variable not found"},
                )
        
        elif params.operation == "list":
            env_vars = dict(os.environ)
            if params.prefix:
                env_vars = {k: v for k, v in env_vars.items() if k.startswith(params.prefix)}
            
            context.logger.info("Listed %d environment variables", len(env_vars))
            return TaskExecutionResult(
                success=True,
                data={"variables": env_vars, "count": len(env_vars)},
            )
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported operation: {params.operation}")
    
    except Exception as e:
        context.logger.error("Environment variable operation failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"Environment variable operation failed: {str(e)}",
            data={"error": str(e)},
        )


class ProcessManagementParameters(TaskParameters):
    """Parameters for process management operations."""

    operation: str = Field(..., description="操作类型: list, find, kill, wait, info")
    process_name: Optional[str] = Field(default=None, description="进程名称")
    process_id: Optional[int] = Field(default=None, description="进程ID")
    signal_type: str = Field(default="TERM", description="终止信号类型 (TERM, KILL, INT)")
    timeout: float = Field(default=10.0, description="等待超时时间（秒）")
    pattern: Optional[str] = Field(default=None, description="进程名称匹配模式")


@global_task_registry.task(
    name="process_mgmt",
    description="Manage system processes",
    parameters_model=ProcessManagementParameters,
)
def process_mgmt_task(context: TaskContext, params: ProcessManagementParameters) -> TaskExecutionResult:
    try:
        if params.operation == "list":
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 'memory_percent']):
                try:
                    proc_info = proc.info
                    if params.pattern and params.pattern not in proc_info['name']:
                        continue
                    processes.append(proc_info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            context.logger.info("Listed %d processes", len(processes))
            return TaskExecutionResult(
                success=True,
                data={"processes": processes, "count": len(processes)},
            )
        
        elif params.operation == "find":
            if not params.process_name:
                return TaskExecutionResult(success=False, message="Process name required for find operation")
            
            found_processes = []
            for proc in psutil.process_iter(['pid', 'name', 'status']):
                try:
                    if params.process_name in proc.info['name']:
                        found_processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            context.logger.info("Found %d processes matching '%s'", len(found_processes), params.process_name)
            return TaskExecutionResult(
                success=True,
                data={"processes": found_processes, "count": len(found_processes)},
            )
        
        elif params.operation == "kill":
            if not params.process_id:
                return TaskExecutionResult(success=False, message="Process ID required for kill operation")
            
            try:
                proc = psutil.Process(params.process_id)
                proc_name = proc.name()
                
                # 发送信号
                signal_num = getattr(signal, f"SIG{params.signal_type}", signal.SIGTERM)
                proc.send_signal(signal_num)
                
                context.logger.info("Sent %s signal to process %d (%s)", params.signal_type, params.process_id, proc_name)
                return TaskExecutionResult(
                    success=True,
                    data={"pid": params.process_id, "name": proc_name, "signal": params.signal_type},
                )
            except psutil.NoSuchProcess:
                return TaskExecutionResult(success=False, message=f"Process {params.process_id} not found")
            except psutil.AccessDenied:
                return TaskExecutionResult(success=False, message=f"Access denied to process {params.process_id}")
        
        elif params.operation == "info":
            if not params.process_id:
                return TaskExecutionResult(success=False, message="Process ID required for info operation")
            
            try:
                proc = psutil.Process(params.process_id)
                proc_info = {
                    "pid": proc.pid,
                    "name": proc.name(),
                    "status": proc.status(),
                    "cpu_percent": proc.cpu_percent(),
                    "memory_percent": proc.memory_percent(),
                    "create_time": proc.create_time(),
                    "cmdline": proc.cmdline(),
                    "cwd": proc.cwd(),
                }
                
                context.logger.info("Retrieved info for process %d", params.process_id)
                return TaskExecutionResult(
                    success=True,
                    data={"process": proc_info},
                )
            except psutil.NoSuchProcess:
                return TaskExecutionResult(success=False, message=f"Process {params.process_id} not found")
            except psutil.AccessDenied:
                return TaskExecutionResult(success=False, message=f"Access denied to process {params.process_id}")
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported operation: {params.operation}")
    
    except Exception as e:
        context.logger.error("Process management failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"Process management failed: {str(e)}",
            data={"error": str(e)},
        )


class SystemInfoParameters(TaskParameters):
    """Parameters for system information gathering."""

    info_type: str = Field(..., description="信息类型: cpu, memory, disk, network, system")
    detailed: bool = Field(default=False, description="是否返回详细信息")


@global_task_registry.task(
    name="system_info",
    description="Gather system information",
    parameters_model=SystemInfoParameters,
)
def system_info_task(context: TaskContext, params: SystemInfoParameters) -> TaskExecutionResult:
    try:
        if params.info_type == "cpu":
            cpu_info = {
                "count": psutil.cpu_count(),
                "count_logical": psutil.cpu_count(logical=True),
                "percent": psutil.cpu_percent(interval=1),
                "freq": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None,
            }
            if params.detailed:
                cpu_info["per_cpu_percent"] = psutil.cpu_percent(interval=1, percpu=True)
                cpu_info["times"] = psutil.cpu_times()._asdict()
            
            return TaskExecutionResult(success=True, data={"cpu": cpu_info})
        
        elif params.info_type == "memory":
            memory_info = {
                "virtual": psutil.virtual_memory()._asdict(),
                "swap": psutil.swap_memory()._asdict(),
            }
            return TaskExecutionResult(success=True, data={"memory": memory_info})
        
        elif params.info_type == "disk":
            disk_info = {
                "usage": {partition.mountpoint: psutil.disk_usage(partition.mountpoint)._asdict() 
                         for partition in psutil.disk_partitions()},
                "io": psutil.disk_io_counters()._asdict() if psutil.disk_io_counters() else None,
            }
            if params.detailed:
                disk_info["partitions"] = [partition._asdict() for partition in psutil.disk_partitions()]
            
            return TaskExecutionResult(success=True, data={"disk": disk_info})
        
        elif params.info_type == "network":
            network_info = {
                "io": psutil.net_io_counters()._asdict(),
                "connections": len(psutil.net_connections()),
            }
            if params.detailed:
                network_info["interfaces"] = {name: stats._asdict() 
                                            for name, stats in psutil.net_io_counters(pernic=True).items()}
                network_info["addresses"] = psutil.net_if_addrs()
            
            return TaskExecutionResult(success=True, data={"network": network_info})
        
        elif params.info_type == "system":
            system_info = {
                "boot_time": psutil.boot_time(),
                "users": [user._asdict() for user in psutil.users()],
                "load_avg": os.getloadavg() if hasattr(os, 'getloadavg') else None,
            }
            return TaskExecutionResult(success=True, data={"system": system_info})
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported info type: {params.info_type}")
    
    except Exception as e:
        context.logger.error("System info gathering failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"System info gathering failed: {str(e)}",
            data={"error": str(e)},
        )


class ServiceManagementParameters(TaskParameters):
    """Parameters for service management operations."""

    operation: str = Field(..., description="操作类型: start, stop, restart, status")
    command: List[str] = Field(..., description="服务启动命令")
    working_directory: Optional[Path] = Field(default=None, description="工作目录")
    environment: Optional[Dict[str, str]] = Field(default=None, description="环境变量")
    timeout: float = Field(default=30.0, description="操作超时时间（秒）")
    background: bool = Field(default=True, description="是否在后台运行")


@global_task_registry.task(
    name="service_mgmt",
    description="Manage long-running services",
    parameters_model=ServiceManagementParameters,
)
def service_mgmt_task(context: TaskContext, params: ServiceManagementParameters) -> TaskExecutionResult:
    try:
        if params.operation == "start":
            if params.background:
                # 后台启动服务
                process = subprocess.Popen(
                    params.command,
                    cwd=str(params.working_directory) if params.working_directory else None,
                    env={**os.environ, **(params.environment or {})},
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                
                context.logger.info("Started service in background: PID %d", process.pid)
                return TaskExecutionResult(
                    success=True,
                    data={
                        "pid": process.pid,
                        "command": params.command,
                        "background": True,
                    },
                )
            else:
                # 前台运行（阻塞）
                result = subprocess.run(
                    params.command,
                    cwd=str(params.working_directory) if params.working_directory else None,
                    env={**os.environ, **(params.environment or {})},
                    capture_output=True,
                    text=True,
                    timeout=params.timeout,
                )
                
                context.logger.info("Service completed with exit code %d", result.returncode)
                return TaskExecutionResult(
                    success=result.returncode == 0,
                    data={
                        "returncode": result.returncode,
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "command": params.command,
                    },
                )
        
        elif params.operation == "status":
            # 检查服务状态（通过进程名）
            service_name = params.command[0] if params.command else ""
            running_processes = []
            
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if service_name in proc.info['name'] or any(service_name in arg for arg in proc.info['cmdline']):
                        running_processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            is_running = len(running_processes) > 0
            context.logger.info("Service status check: %s (%d processes)", 
                              "running" if is_running else "stopped", len(running_processes))
            
            return TaskExecutionResult(
                success=True,
                data={
                    "running": is_running,
                    "processes": running_processes,
                    "count": len(running_processes),
                },
            )
        
        else:
            return TaskExecutionResult(success=False, message=f"Unsupported operation: {params.operation}")
    
    except subprocess.TimeoutExpired:
        return TaskExecutionResult(
            success=False,
            message=f"Service operation timed out after {params.timeout} seconds",
        )
    except Exception as e:
        context.logger.error("Service management failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"Service management failed: {str(e)}",
            data={"error": str(e)},
        )