from typing import Any

from .browser_theme import distinct_surface, render_manifest
from .core import target_colours


def render_helium_theme(theme: dict[str, Any]) -> str:
    colours = target_colours(theme, "helium")
    background = colours["background"]
    text = colours["foreground"]
    inactive = distinct_surface(background, colours["surface_alt"], colours["surface"], text)
    # Helium places the toolbar beside the tabs in compact mode. The active
    # tab inherits the toolbar colour, so paint inactive tabs explicitly.
    return render_manifest("Blox Helium theme", {
        "frame": background,
        "frame_inactive": background,
        "toolbar": background,
        "toolbar_text": text,
        "background_tab": inactive,
        "background_tab_inactive": inactive,
        "tab_text": text,
        "tab_background_text": text,
        "tab_background_text_inactive": text,
        "bookmark_text": text,
        "toolbar_button_icon": text,
        "omnibox_background": inactive,
        "omnibox_text": text,
        "ntp_background": background,
        "ntp_text": text,
        "button_background": colours["accent"],
    })
