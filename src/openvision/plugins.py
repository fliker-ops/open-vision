"""Third-party tools via the ``openvision.plugins`` entry point group.

A plugin package exposes ``def register(registry: ToolRegistry) -> None`` and declares::

    [project.entry-points."openvision.plugins"]
    my_plugin = "my_package.vision_plugin:register"
"""

from __future__ import annotations

import logging
from importlib.metadata import entry_points
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openvision.tools.base import ToolRegistry

log = logging.getLogger(__name__)


def load_plugins(registry: ToolRegistry) -> list[str]:
    loaded: list[str] = []
    for ep in entry_points(group="openvision.plugins"):
        try:
            ep.load()(registry)
            loaded.append(ep.name)
        except Exception as exc:  # a broken plugin must never take the assistant down
            log.warning("Plugin %s failed to load: %s", ep.name, exc)
    return loaded
