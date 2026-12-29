"""Détection du système et comportements propres à Windows, testables depuis n'importe quel OS."""

from __future__ import annotations

import shutil
from pathlib import Path, PureWindowsPath

import pytest

from experts.core.system import SYSTEM, detect, os_name
from experts.tools.validators import RUFF, YAMLLINT, validate_content


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        ("win32", "windows"),
        ("cygwin", "windows"),
        ("darwin", "macos"),
        ("linux", "linux"),
        ("freebsd14", "linux"),
    ],
)
def test_os_name(platform: str, expected: str) -> None:
    assert os_name(platform) == expected


def test_current_system_is_detected() -> None:
    assert SYSTEM.os in {"windows", "macos", "linux"}
    assert SYSTEM.label


def test_windows_dirs_and_hotkey() -> None:
    system = detect("win32", {"LOCALAPPDATA": r"C:\Users\b\AppData\Local"}, Path("/h"), "11")
    assert PureWindowsPath(system.data_dir) == PureWindowsPath(r"C:\Users\b\AppData\Local\experts")
    assert system.cache_dir == system.data_dir / "cache"
    assert system.hotkey == "<cmd>+<alt>+e"  # pas Ctrl+Alt : c'est AltGr sur un clavier AZERTY
    assert system.label == "Windows 11"


def test_linux_follows_xdg() -> None:
    assert detect("linux", {}, Path("/h"), "6").data_dir == Path("/h/.local/share/experts")
    custom = detect("linux", {"XDG_DATA_HOME": "/d", "XDG_CACHE_HOME": "/c"}, Path("/h"), "6")
    assert (custom.data_dir, custom.cache_dir) == (Path("/d/experts"), Path("/c/experts"))


def test_macos_dirs() -> None:
    system = detect("darwin", {}, Path("/h"), "24")
    assert system.data_dir == Path("/h/Library/Application Support/experts")


def test_hotkey_override() -> None:
    assert detect("win32", {"EXPERTS_HOTKEY": "<ctrl>+<shift>+<f9>"}, Path("/h"), "").hotkey == (
        "<ctrl>+<shift>+<f9>"
    )


def test_windows_command_keeps_backslashes() -> None:
    system = detect("win32", {}, Path("/h"), "11")
    assert system.split_command(r"ruff check C:\Users\bryam\app.py") == [
        "ruff",
        "check",
        r"C:\Users\bryam\app.py",
    ]
    assert system.split_command(r'"C:\Program Files\x.exe" -t "mon image" .') == [
        r"C:\Program Files\x.exe",
        "-t",
        "mon image",
        ".",
    ]
    assert system.split_command("echo a; touch b") == ["echo", "a;", "touch", "b"]  # rien d'interprété


def test_posix_command_split() -> None:
    assert detect("linux", {}, Path("/h"), "6").split_command("echo 'a b' c") == ["echo", "a b", "c"]


def test_prompt_mentions_system() -> None:
    assert "Windows" in detect("win32", {}, Path("/h"), "11").prompt_hint()
    assert "Linux" in detect("linux", {}, Path("/h"), "6").prompt_hint()


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff absent")
def test_crlf_content_keeps_line_numbers() -> None:
    # Avant la correction, Windows écrivait \r\r\n et ruff voyait la ligne 3 en ligne 5.
    found = validate_content("app.py", "x = 1\r\n\r\nimport os\r\n", [RUFF])
    assert [(d.code, d.line) for d in found] == [("F401", 3)]


@pytest.mark.skipif(shutil.which("yamllint") is None, reason="yamllint absent")
def test_yamllint_accepts_crlf() -> None:
    found = validate_content("config.yaml", "a: 1\r\nb: 2\r\na: 3\r\n", [YAMLLINT])
    assert [(d.line, d.code) for d in found] == [(3, "key-duplicates")]
