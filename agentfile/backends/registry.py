"""Backend registry: name -> Backend.

A plain dict, deliberately. There are two backends planned, not twenty, so an
entry-point plugin-discovery framework would be premature (design: explicit over
clever). Add a backend by importing it and calling `register()`.
"""

from __future__ import annotations

from ..errors import BackendError
from .agno import AgnoBackend
from .base import Backend

_REGISTRY: dict[str, Backend] = {}


def register(backend: Backend) -> None:
    _REGISTRY[backend.name] = backend


def get(name: str) -> Backend:
    """Return the backend for `name`, or raise a typed BackendError."""
    backend = _REGISTRY.get(name)
    if backend is None:
        available = ", ".join(sorted(_REGISTRY)) or "(none)"
        raise BackendError(
            problem=f"Unknown backend: `{name}`.",
            cause=f"No backend is registered under that name. Available: {available}.",
            fix="Set `backend: agno` in the spec, or pass a supported `--backend`.",
        )
    return backend


def names() -> list[str]:
    return sorted(_REGISTRY)


# Register the built-in backends.
register(AgnoBackend())
