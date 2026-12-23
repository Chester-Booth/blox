from typing import Any

from .browser_theme import distinct_surface, render_manifest
from .core import contrast_ratio, target_colours


def render_helium_theme(theme: dict[str, Any]) -> str:
    colours = target_colours(theme, "helium")
    background = colours["background"]
    text = colours["foreground"]
    surface = colours["surface_alt"]
    midpoint = "#" + bytes(
        (a + b) // 2 for a, b in zip(bytes.fromhex(background[1:]), bytes.fromhex(surface[1:]))
    ).hex()
    strip = distinct_surface(background, midpoint, background, text)
    active_text = colours["accent"] if contrast_ratio(colours["accent"], strip) >= 4.5 else text
    inactive_text = colours["muted"] if contrast_ratio(colours["muted"], background) >= 4.5 else text

    # Helium places the toolbar beside the tabs in compact mode. The active
    # tab inherits the toolbar colour, so paint inactive tabs explicitly.
    return render_manifest("Blox Helium theme", {
        "frame": strip,
        "frame_inactive": strip,
        "toolbar": strip,
        "toolbar_text": text,
        "background_tab": background,
        "background_tab_inactive": background,
        "tab_text": active_text,
        "tab_background_text": inactive_text,
        "tab_background_text_inactive": inactive_text,
        "bookmark_text": text,
        "toolbar_button_icon": text,
        "omnibox_background": surface,
        "omnibox_text": text,
        "ntp_background": background,
        "ntp_text": text,
        "button_background": colours["accent"],
    })
