"""Allowlisted source reader for the Code Explained tab. Only named modules can be read; no path input is accepted."""

from __future__ import annotations

from pathlib import Path

from app.config import BACKEND_DIR

SOURCE_MODULES: dict[str, str] = {
    "config": "app/config.py",
    "errors": "app/errors.py",
    "contracts": "app/contracts.py",
    "auth": "app/auth.py",
    "policy": "app/policy.py",
    "scaling": "app/scaling.py",
    "cluster": "app/cluster.py",
    "services": "app/services.py",
    "manifests": "app/manifests.py",
    "topology": "app/topology.py",
    "db": "app/db.py",
    "api": "app/api.py",
    "main": "app/main.py",
}


def read_module(module: str) -> tuple[str, str]:
    """Return (relative path, content) for an allowlisted module. Raises KeyError for anything else."""
    relative = SOURCE_MODULES[module]
    path = (BACKEND_DIR / relative).resolve()
    if BACKEND_DIR.resolve() not in path.parents:
        raise KeyError(module)
    return relative, Path(path).read_text(encoding="utf-8")
