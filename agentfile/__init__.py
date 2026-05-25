"""agentfile — define AI agents in YAML, run them on existing frameworks.

Public API:
    from agentfile import load_spec, AgentSpec, Trace
    from agentfile.backends import get as get_backend
"""

from __future__ import annotations

from .errors import AgentfileError
from .spec import AgentSpec, Trace, load_spec

__all__ = ["AgentfileError", "AgentSpec", "Trace", "load_spec", "__version__"]

__version__ = "0.0.1"
