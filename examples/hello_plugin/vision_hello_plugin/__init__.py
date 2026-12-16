"""Minimal Open Vision plugin: `pip install -e examples/hello_plugin`."""

from openvision.safety.permissions import Risk


def register(registry):
    @registry.tool(risk=Risk.SAFE, toolkit="hello")
    def greet_in_style(ctx, name: str, style: str = "pirate") -> str:
        """Greet someone in a fun style.

        Args:
            name: Who to greet.
            style: "pirate" or "robot".
        """
        if style == "robot":
            return f"GREETINGS, {name.upper()}. BEEP."
        return f"Ahoy, {name}! ☠️"
