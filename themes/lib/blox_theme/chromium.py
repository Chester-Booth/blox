from typing import Any

from .browser_theme import distinct_surface, render_manifest
from .core import target_colours


def render_chromium_theme(theme: dict[str, Any]) -> str:
    colours = target_colours(theme, "chromium")
    active = colours["background"]
    inactive = distinct_surface(active, colours["surface_alt"], colours["surface"], colours["foreground"])
    return render_manifest("Blox Chromium theme", {
        "frame": inactive,
        "frame_inactive": inactive,
        "toolbar": active,
        "tab_text": colours["foreground"],
        "tab_background_text": colours["foreground"],
        "bookmark_text": colours["foreground"],
        "toolbar_button_icon": colours["foreground"],
        "omnibox_background": colours["surface_alt"],
        "omnibox_text": colours["foreground"],
        "omnibox_results_bg": colours["surface"],
        "omnibox_results_text": colours["foreground"],
        "ntp_background": colours["background"],
        "ntp_text": colours["foreground"],
        "button_background": colours["accent"],
    })
