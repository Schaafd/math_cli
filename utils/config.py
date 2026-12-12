"""Configuration management for math_cli with user preferences."""

import os
from pathlib import Path
from typing import Dict, Any

from utils.serialization import atomic_write_json, load_json


class ConfigManager:
    """Manage user configuration and preferences."""

    def __init__(self):
        """Initialize the configuration manager."""
        # Set up config directory
        self.config_dir = self._get_config_dir()
        self.config_file = self.config_dir / "config.json"

        # Default configuration
        self.defaults = {
            "theme": "default",
            "colors_enabled": True,
            "animations_enabled": True,
            "special_number_animations_enabled": False,
            "show_tips": True,
            "show_toolbar": True,
            "history_limit": 1000,
            "auto_save_history": True,
            "auto_save_session": False,
            "tab_complete_on_type": False,
            "show_operation_count": True,
            "date_format": "%Y-%m-%d %H:%M:%S",
            "number_format": "auto",  # auto, comma, scientific, raw
            "decimal_places": 6,
            # Accessibility settings (Phase 4)
            "screen_reader_mode": False,
            "high_contrast": False,
            "reduce_motion": False,
            "keyboard_only": False,
            "large_text": False,
            "verbose_output": False,
        }

        # Load or create configuration
        self.warning = ""
        self._preserve_original = False
        self.config = self._load_config()

    def _get_config_dir(self) -> Path:
        """Get the configuration directory path.

        Returns:
            Path to the configuration directory
        """
        # Use XDG_CONFIG_HOME if available, otherwise ~/.config
        if os.name == "nt":
            # Windows: use APPDATA
            base_dir = Path(os.environ.get("APPDATA", Path.home()))
        else:
            # Unix-like: use XDG_CONFIG_HOME or ~/.config
            base_dir = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))

        config_dir = base_dir / "math_cli"

        # Create directory if it doesn't exist
        config_dir.mkdir(parents=True, exist_ok=True)

        return config_dir

    def _validate(self, data: dict) -> None:
        if not isinstance(data, dict):
            raise ValueError("Expected a settings object")
        for key, value in data.items():
            if key in self.defaults and type(value) is not type(self.defaults[key]):
                raise ValueError(f"Invalid type for {key}")
        if not 1 <= data.get("history_limit", 1000) <= 100_000:
            raise ValueError("history_limit must be between 1 and 100000")
        if not 0 <= data.get("decimal_places", 6) <= 100:
            raise ValueError("decimal_places must be between 0 and 100")

    def _load_config(self) -> Dict[str, Any]:
        if self.config_file.exists():
            try:
                data = load_json(self.config_file)
                self._validate(data)
                return {**self.defaults, **data}
            except (OSError, TypeError, ValueError) as exc:
                self.warning = (
                    f"Check config.json. Using defaults and keeping the original file. {exc}"
                )
                self._preserve_original = True
        else:
            self._save_config(self.defaults)
        return self.defaults.copy()

    def _save_config(self, config: Dict[str, Any]) -> bool:
        try:
            atomic_write_json(self.config_file, config)
            self.warning = ""
            return True
        except (OSError, TypeError, ValueError) as exc:
            self.warning = f"Could not save config.json. {exc}"
            return False

    def get(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)

    def set(self, key: str, value: Any, save: bool = True) -> bool:
        return self.update({key: value}, save)

    def update(self, updates: Dict[str, Any], save: bool = True) -> bool:
        if save and self._preserve_original:
            return False
        candidate = {**self.config, **updates}
        try:
            self._validate(candidate)
        except ValueError as exc:
            self.warning = str(exc)
            return False
        if save and not self._save_config(candidate):
            return False
        self.config = candidate
        return True

    def reset(self, save: bool = True) -> bool:
        if save:
            if not self._save_config(self.defaults):
                return False
            self._preserve_original = False
        self.config = self.defaults.copy()
        return True

    def get_all(self) -> Dict[str, Any]:
        """Get all configuration values.

        Returns:
            Complete configuration dictionary
        """
        return self.config.copy()

    def show_config(self):
        """Display current configuration in a readable format."""
        from utils.visual import console, preferences
        from rich.table import Table
        from rich import box

        if not preferences.colors_enabled:
            print("\nCurrent Configuration:")
            for key, value in sorted(self.config.items()):
                print(f"  {key}: {value}")
            print(f"\nConfig file: {self.config_file}")
            return

        table = Table(
            title="Math CLI Configuration",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan",
        )

        table.add_column("Setting", style="yellow")
        table.add_column("Value", style="green")

        for key, value in sorted(self.config.items()):
            # Format value nicely
            if isinstance(value, bool):
                value_str = "✓" if value else "✗"
                style = "green" if value else "red"
            else:
                value_str = str(value)
                style = "white"

            table.add_row(key, f"[{style}]{value_str}[/{style}]")

        console.print(table)
        console.print(f"\n[dim]Config file: {self.config_file}[/dim]")


# Global configuration instance
_config_instance = None


def get_config() -> ConfigManager:
    """Get the global configuration instance.

    Returns:
        ConfigManager instance
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigManager()
    return _config_instance
