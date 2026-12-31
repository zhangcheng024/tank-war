# -*- coding: utf-8 -*-
"""坦克大战 卸载程序（支持 /S 静默卸载）"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import winreg

APP_NAME = "坦克大战"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\TankWar"
DETACHED_PROCESS = 0x00000008
CREATE_NO_WINDOW = 0x08000000


def _desktop_dir() -> str:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0, None, 0, buf)
    return buf.value or os.path.join(os.path.expanduser("~"), "Desktop")


def _start_menu_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")


def _remove_link(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _remove_registry() -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0,
                            winreg.KEY_ALL_ACCESS) as key:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KEY)
    except OSError:
        pass


def main() -> int:
    args = [a.lower() for a in sys.argv[1:]]
    silent = "/s" in args or "--silent" in args
    if getattr(sys, "frozen", False):
        here = os.path.dirname(os.path.abspath(sys.executable))
    else:
        here = os.path.dirname(os.path.abspath(__file__))

    if not os.path.exists(os.path.join(here, "install.json")):
        if not silent:
            ctypes.windll.user32.MessageBoxW(
                0, "未找到安装信息，无法执行卸载。", APP_NAME, 0x10)
        return 1

    if not silent:
        ret = ctypes.windll.user32.MessageBoxW(
            0, f"确定要卸载《{APP_NAME}》吗？\n\n安装目录中的游戏文件将被删除：\n{here}",
            "卸载确认", 0x44)  # MB_YESNO | MB_ICONQUESTION
        if ret != 6:
            return 0

    _remove_link(os.path.join(_desktop_dir(), f"{APP_NAME}.lnk"))
    sm_dir = os.path.join(_start_menu_dir(), APP_NAME)
    _remove_link(os.path.join(sm_dir, f"{APP_NAME}.lnk"))
    try:
        os.rmdir(sm_dir)
    except OSError:
        pass
    _remove_registry()

    # 延迟 2 秒后删除自身目录（避免文件占用）
    subprocess.Popen(
        f'cmd /c timeout /t 2 /nobreak >nul & rmdir /s /q "{here}"',
        creationflags=DETACHED_PROCESS | CREATE_NO_WINDOW,
    )
    if not silent:
        ctypes.windll.user32.MessageBoxW(
            0, f"《{APP_NAME}》已卸载。", APP_NAME, 0x40)
    return 0


if __name__ == "__main__":
    sys.exit(main())
