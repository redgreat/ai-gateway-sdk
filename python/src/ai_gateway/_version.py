from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("ai-gateway-sdk")
except PackageNotFoundError:  # pragma: no cover - 未安装形态（源码直跑）
    __version__ = "0.0.0.dev0"
