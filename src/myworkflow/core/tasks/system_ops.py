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


class DesktopNotificationParameters(TaskParameters):
    """Parameters for desktop notifications."""
    
    title: str = Field(..., description="通知标题")
    message: str = Field(..., description="通知内容")
    icon: Optional[str] = Field(default=None, description="图标路径")
    timeout: int = Field(default=5000, description="显示时长(毫秒)")
    urgency: str = Field(default="normal", description="紧急程度: low, normal, critical")
    content_from_task: Optional[str] = Field(default=None, description="从前序任务获取内容")
    content_key: str = Field(default="data", description="提取内容的键")


def _is_wsl() -> bool:
    """检测是否运行在 WSL 环境中"""
    try:
        with open('/proc/version', 'r') as f:
            version_info = f.read().lower()
            return 'microsoft' in version_info or 'wsl' in version_info
    except (FileNotFoundError, PermissionError):
        return False


def _send_windows_notification(title: str, message: str, timeout: int = 5000) -> subprocess.CompletedProcess:
    """通过 PowerShell 发送 Windows 桌面通知"""
    # 转换超时时间从毫秒到秒
    timeout_seconds = max(1, timeout // 1000)
    
    # PowerShell 脚本来发送 Windows 通知
    ps_script = f"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon = [System.Drawing.SystemIcons]::Information
$notify.BalloonTipTitle = "{title}"
$notify.BalloonTipText = "{message}"
$notify.BalloonTipIcon = "Info"
$notify.Visible = $true
$notify.ShowBalloonTip({timeout_seconds * 1000})
Start-Sleep -Seconds {timeout_seconds}
$notify.Dispose()
"""
    
    # 执行 PowerShell 命令
    cmd = ["powershell.exe", "-Command", ps_script]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30.0)


@global_task_registry.task(
    name="desktop_notification",
    description="Send desktop notification using system notification service (supports WSL)",
    parameters_model=DesktopNotificationParameters,
)
def desktop_notification_task(context: TaskContext, params: DesktopNotificationParameters) -> TaskExecutionResult:
    """Send desktop notification using appropriate method for the current environment."""
    
    try:
        message = params.message
        
        # 从前序任务获取内容
        if params.content_from_task:
            task_results = context.metadata.get("task_results", {})
            if params.content_from_task in task_results:
                task_result = task_results[params.content_from_task]
                if hasattr(task_result, 'data') and isinstance(task_result.data, dict):
                    content = task_result.data.get(params.content_key, "")
                    if content:
                        message = f"{params.message}\n{content}"
                        context.logger.info("Enhanced notification message with content from task %s", params.content_from_task)
        
        context.logger.info("Sending desktop notification: %s", params.title)
        
        # 检测环境并选择合适的通知方式
        if _is_wsl():
            context.logger.info("Detected WSL environment, using Windows PowerShell notification")
            try:
                result = _send_windows_notification(params.title, message, params.timeout)
                
                if result.returncode == 0:
                    context.logger.info("Windows desktop notification sent successfully")
                    return TaskExecutionResult(
                        success=True,
                        data={
                            "title": params.title,
                            "message": message,
                            "method": "windows_powershell",
                            "environment": "wsl"
                        }
                    )
                else:
                    error_msg = f"PowerShell notification failed with exit code {result.returncode}"
                    if result.stderr:
                        error_msg += f": {result.stderr.strip()}"
                    
                    context.logger.error("Windows notification failed: %s", error_msg)
                    return TaskExecutionResult(
                        success=False,
                        message=error_msg
                    )
                    
            except FileNotFoundError:
                error_msg = "powershell.exe not found. Please ensure PowerShell is available in WSL."
                context.logger.error(error_msg)
                return TaskExecutionResult(success=False, message=error_msg)
        
        else:
            # 原有的 Linux notify-send 逻辑
            context.logger.info("Using Linux notify-send")
            
            # 构建 notify-send 命令
            cmd = ["notify-send"]
            
            # 添加选项
            if params.timeout > 0:
                cmd.extend(["--expire-time", str(params.timeout)])
            
            if params.urgency in ["low", "normal", "critical"]:
                cmd.extend(["--urgency", params.urgency])
            
            if params.icon:
                icon_path = Path(params.icon).expanduser()
                if icon_path.exists():
                    cmd.extend(["--icon", str(icon_path)])
            
            # 添加标题和消息
            cmd.extend([params.title, message])
            
            # 执行通知命令
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10.0
            )
            
            if result.returncode == 0:
                context.logger.info("Linux desktop notification sent successfully")
                return TaskExecutionResult(
                    success=True,
                    data={
                        "title": params.title,
                        "message": message,
                        "method": "notify-send",
                        "environment": "linux",
                        "command": " ".join(cmd)
                    }
                )
            else:
                error_msg = f"notify-send failed with exit code {result.returncode}"
                if result.stderr:
                    error_msg += f": {result.stderr.strip()}"
                
                context.logger.error("Desktop notification failed: %s", error_msg)
                return TaskExecutionResult(
                    success=False,
                    message=error_msg
                )
            
    except subprocess.TimeoutExpired:
        error_msg = "Desktop notification timed out"
        context.logger.error(error_msg)
        return TaskExecutionResult(success=False, message=error_msg)
        
    except FileNotFoundError as e:
        if _is_wsl():
            error_msg = "powershell.exe not found in WSL environment"
        else:
            error_msg = "notify-send command not found. Please install libnotify-bin package."
        context.logger.error(error_msg)
        return TaskExecutionResult(success=False, message=error_msg)
        
    except Exception as e:
        error_msg = f"Unexpected error sending desktop notification: {e}"
        context.logger.error(error_msg)
        return TaskExecutionResult(success=False, message=error_msg)