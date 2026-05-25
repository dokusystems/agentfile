"""Backends: turn an AgentSpec into a runnable agent on a specific framework."""

from .base import Backend
from .registry import get, names, register

__all__ = ["Backend", "get", "names", "register"]
