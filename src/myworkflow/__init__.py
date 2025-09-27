"""MyWorkflow package providing a CLI orchestrator for daily tasks."""

from .bootstrap import Bootstrapper, bootstrap

__all__ = ["Bootstrapper", "bootstrap"]
