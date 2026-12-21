from aqt import mw

from typing import Any
from copy import deepcopy

from ..gui import notifications
from .constants import (
    CONFIG,
    ADDON_PACKAGE,
    DEFAULT_PROFILE_SETTINGS,
)

def ensure_addon_profiles_default_values():
    profiles = CONFIG.setdefault("Profiles", {})
    changed = False

    for profile_settings in profiles.values():
        if not isinstance(profile_settings, dict):
            continue
        for default_key, default_value in DEFAULT_PROFILE_SETTINGS.items():
            if default_key not in profile_settings:
                profile_settings[default_key] = deepcopy(default_value)
                changed = True

    if changed:
        mw.addonManager.writeConfig(ADDON_PACKAGE, CONFIG)


def insert_profile_settings_in_config(profile_settings_dict: dict[str, dict[str, Any]]):
    if CONFIG:
        profiles_dict = CONFIG.setdefault("Profiles", {})
        profile_name = next(iter(profile_settings_dict))

        if profile_name in profiles_dict:
            notifications.profile_with_such_name_already_exists(profile_name)
            return False
        else:
            profiles_dict.update(profile_settings_dict)
            mw.addonManager.writeConfig(ADDON_PACKAGE, CONFIG)
            return True
    else:
        notifications.config_not_found_error()
        return False


def update_profile_settings_name(profile_settings_dict, profile_name_was_edited: bool, original_profile_name: str | None=None):
    if CONFIG:
        profiles_dict = CONFIG.setdefault("Profiles", {})
    else:
        notifications.config_not_found_error()
        return False

    profile_name = next(iter(profile_settings_dict))

    if profile_name_was_edited:
        if profile_name in profiles_dict:
            notifications.profile_with_such_name_already_exists(profile_name)
            return False

        if not original_profile_name:
            return False

        new_profiles_dict = sort_profiles_dict(original_profile_name, profile_settings_dict, profiles_dict)
        profiles_dict.clear()
        profiles_dict.update(new_profiles_dict)
    else:
        profiles_dict.update(profile_settings_dict)

    mw.addonManager.writeConfig(ADDON_PACKAGE, CONFIG)
    return True


def get_profile_settings_from_config(profile_name: str) -> dict[str, type]:
    profile_settings = CONFIG.get("Profiles")[profile_name]
    return profile_settings


def delete_profile_from_config(profile_name: str):
    profiles = CONFIG.setdefault("Profiles", {})
    profiles.pop(profile_name)

    mw.addonManager.writeConfig(ADDON_PACKAGE, CONFIG)


def sort_profiles_dict(original_profile_name: str, edited_profile_settings_dict: dict[str, dict[str, Any]], profiles_dict):
    new_profiles_dict = dict()

    for profile_name, profile_settings in profiles_dict.items():
        if profile_name == original_profile_name:
            new_profiles_dict.update(edited_profile_settings_dict)
        else:
            new_profiles_dict[profile_name] = profile_settings

    return new_profiles_dict
