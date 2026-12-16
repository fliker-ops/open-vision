# Writing plugins

A plugin is any installed Python package that exposes a `register(registry)` function under
the `openvision.plugins` entry point group.

```python
from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError


def register(registry):
    @registry.tool(risk=Risk.CONFIRM, toolkit="home")
    def lights(ctx, room: str, on: bool = True) -> str:
        """Turn the lights of a room on or off.

        Args:
            room: Room name, e.g. "sala".
            on: True to switch on.
        """
        if not ctx.permissions.request("Lights", f"{room} → {on}", Risk.CONFIRM):
            raise ToolError("User declined.")
        ...
        return f"Lights in {room} {'on' if on else 'off'}."
```

```toml
[project.entry-points."openvision.plugins"]
home = "my_package.vision_plugin:register"
```

## Rules of thumb

* Type every parameter: the JSON schema is generated from the hints.
* The first paragraph of the docstring is what the model reads. Say *when* to use the tool.
* Describe each parameter in an `Args:` section.
* Raise `ToolError` with a helpful message; the model sees it and can recover.
* Anything that changes the user's system must call `ctx.permissions.request(...)`.
* Use `ctx.memory` for persistence and `ctx.emit(...)` to notify the UI.
* Add Spanish and English keywords to `tools/selection.py` (or ask the model to use
  `find_tools`) so your toolkit is loaded when relevant.

A complete example lives in [`examples/hello_plugin`](../examples/hello_plugin).
