from __future__ import annotations

import sys

from .interactive import run_interactive
from .main import app


def main() -> None:
    """Entry point for the `mw` executable.

    当提供命令行参数时，直接交给 Typer 解析；
    否则进入交互式 shell。
    """

    if len(sys.argv) > 1:
        # 检查是否有增强模式标志
        if "--enhanced" in sys.argv or "-e" in sys.argv:
            # 移除增强模式标志，避免传递给Typer
            sys.argv = [arg for arg in sys.argv if arg not in ["--enhanced", "-e"]]
            run_interactive(enhanced=True)
        else:
            app(prog_name="mw")
    else:
        run_interactive()


__all__ = ["main"]
