"""Détection du système d'exploitation, une seule fois au démarrage.

Tout ce qui dépend du système passe par ici, pour que le reste du code ne
teste jamais `sys.platform` lui-même :
- dossiers de données et de cache, aux emplacements habituels de chaque système
  (%LOCALAPPDATA% sous Windows, ~/Library sous macOS, XDG sous Linux) ;
- découpage des commandes de `run_command` : règles POSIX sous Linux/macOS,
  règles Windows sinon (les `\\` des chemins `C:\\Users\\…` sont gardés) ;
- raccourci global : Ctrl+Alt+E tape « € » sur un clavier AZERTY sous Windows
  (Ctrl+Alt = AltGr), donc Win+Alt+E là-bas ;
- une ligne pour le prompt, pour que le modèle propose des commandes du bon système.

`detect()` prend le système et l'environnement en arguments : on teste les trois
cas depuis n'importe quelle machine.
"""

from __future__ import annotations

import os
import platform
import shlex
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

OsName = Literal["windows", "macos", "linux"]

APP_NAME = "experts"
_LABELS: dict[OsName, str] = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}
# Format pynput, puis le libellé affiché dans le menu.
_HOTKEYS: dict[OsName, tuple[str, str]] = {
    "windows": ("<cmd>+<alt>+e", "Win+Alt+E"),
    "macos": ("<ctrl>+<alt>+e", "Ctrl+Option+E"),
    "linux": ("<ctrl>+<alt>+e", "Ctrl+Alt+E"),
}


def os_name(sys_platform: str = sys.platform) -> OsName:
    if sys_platform.startswith(("win32", "cygwin", "msys")):
        return "windows"
    if sys_platform == "darwin":
        return "macos"
    return "linux"  # Linux et les autres Unix (BSD…) suivent les mêmes conventions


@dataclass(frozen=True, slots=True)
class System:
    os: OsName
    version: str
    data_dir: Path
    cache_dir: Path
    hotkey: str
    hotkey_label: str

    @property
    def is_windows(self) -> bool:
        return self.os == "windows"

    @property
    def label(self) -> str:
        return f"{_LABELS[self.os]} {self.version}".strip()

    def split_command(self, command: str) -> list[str]:
        """Découpe une commande en argv, sans shell, selon les règles du système."""
        if not self.is_windows:
            return shlex.split(command)
        # Mode non POSIX : `\` reste un caractère normal, mais les guillemets restent collés
        # aux mots ("C:\Program Files\x" → '"C:\Program Files\x"') : on les retire.
        return [_unquote(t) for t in shlex.split(command, posix=False)]

    def prompt_hint(self) -> str:
        """Phrase ajoutée au prompt de chaque expert."""
        if self.is_windows:
            return (
                f"Système de l'utilisateur : {self.label}. Propose des commandes et des chemins Windows "
                "(PowerShell, `\\`). run_command n'a pas de shell : pas de commandes internes "
                "comme dir, type ou cd, appelle directement le programme (ex. : ruff, docker, kubectl)."
            )
        return (
            f"Système de l'utilisateur : {self.label}. run_command n'a pas de shell : "
            "pas de tubes, redirections ni variables."
        )


def _unquote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    return token


def _env_dir(env: Mapping[str, str], name: str, fallback: Path) -> Path:
    raw = env.get(name)
    return Path(raw) if raw else fallback


def detect(
    sys_platform: str = sys.platform,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    version: str | None = None,
) -> System:
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    name = os_name(sys_platform)
    if name == "windows":
        base = _env_dir(env, "LOCALAPPDATA", home / "AppData" / "Local") / APP_NAME
        data_dir, cache_dir = base, base / "cache"
    elif name == "macos":
        data_dir = home / "Library" / "Application Support" / APP_NAME
        cache_dir = home / "Library" / "Caches" / APP_NAME
    else:
        data_dir = _env_dir(env, "XDG_DATA_HOME", home / ".local" / "share") / APP_NAME
        cache_dir = _env_dir(env, "XDG_CACHE_HOME", home / ".cache") / APP_NAME
    hotkey, label = _HOTKEYS[name]
    return System(
        os=name,
        version=platform.release() if version is None else version,
        data_dir=data_dir,
        cache_dir=cache_dir,
        hotkey=env.get("EXPERTS_HOTKEY", hotkey),
        hotkey_label=env.get("EXPERTS_HOTKEY", label),
    )


SYSTEM = detect()
