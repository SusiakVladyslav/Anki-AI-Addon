from aqt import gui_hooks
from aqt import mw

if mw is not None:
    from .gui.menus.browser_menu import setup_browser_menu
    from .gui.menus.tools_menu import setup_tools_menu
    from .utils.config_utils import ensure_addon_profiles_default_values

    gui_hooks.profile_did_open.append(ensure_addon_profiles_default_values)

    setup_tools_menu()
    gui_hooks.browser_menus_did_init.append(setup_browser_menu)

