# -*- coding: utf-8 -*-
"""坦克大战 安装程序（支持玩家自选安装目录）

用法：
    双击运行 → 图形界面选择目录安装
    命令行：
        TankWar-Setup.exe --silent --dir "D:\\Games\\TankWar" [--no-shortcuts]
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
import zipfile

APP_NAME = "坦克大战"
APP_VERSION = "1.0.0"
PUBLISHER = "TankWar Studio"
EXE_NAME = "TankWar.exe"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\TankWar"
CREATE_NO_WINDOW = 0x08000000


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def default_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", "TankWar")


def desktop_dir() -> str:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0, None, 0, buf)  # CSIDL_DESKTOP
    return buf.value or os.path.join(os.path.expanduser("~"), "Desktop")


def start_menu_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")


def _make_shortcut(link: str, target: str, workdir: str) -> bool:
    script = (
        "$w = New-Object -ComObject WScript.Shell\n"
        f"$s = $w.CreateShortcut('{link}')\n"
        f"$s.TargetPath = '{target}'\n"
        f"$s.WorkingDirectory = '{workdir}'\n"
        f"$s.IconLocation = '{target},0'\n"
        f"$s.Description = '{APP_NAME}'\n"
        "$s.Save()\n"
    )
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(script)
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
            creationflags=CREATE_NO_WINDOW, capture_output=True, timeout=60,
        )
        return os.path.exists(link)
    except Exception:
        return False
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _write_registry(target: str, size_kb: int) -> None:
    exe = os.path.join(target, EXE_NAME)
    unins = os.path.join(target, "Uninstall.exe")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, target)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{exe},0")
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{unins}"')
        winreg.SetValueEx(key, "QuietUninstallString", 0, winreg.REG_SZ, f'"{unins}" /S')
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def install(target: str, with_shortcuts: bool = True, progress=None) -> tuple[bool, str]:
    """把 payload.zip 解压到目标目录并写入快捷方式 / 卸载信息。"""
    payload = resource("payload.zip")
    if not os.path.exists(payload):
        return False, "安装包数据缺失（payload.zip 未找到）"

    target = os.path.abspath(target)
    try:
        os.makedirs(target, exist_ok=True)
        probe = os.path.join(target, ".write_test")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
    except OSError as exc:
        return False, f"无法写入该目录：{exc}\n请选择其它位置，或以管理员身份运行。"

    total_size = 0
    try:
        with zipfile.ZipFile(payload) as zf:
            members = zf.namelist()
            total = max(1, len(members))
            for i, name in enumerate(members):
                if progress and i % 12 == 0:
                    progress(int(i * 100 / total), f"正在释放文件 {i + 1}/{total}")
                safe = os.path.normpath(name).lstrip("\\/")
                if safe.startswith(".."):
                    continue
                dest = os.path.join(target, safe)
                if name.endswith("/"):
                    os.makedirs(dest, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with zf.open(name) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out, 1024 * 256)
                try:
                    total_size += os.path.getsize(dest)
                except OSError:
                    pass
    except (OSError, zipfile.BadZipFile) as exc:
        return False, f"文件释放失败：{exc}"

    if progress:
        progress(94, "正在创建快捷方式")

    exe = os.path.join(target, EXE_NAME)
    created = []
    if with_shortcuts:
        if _make_shortcut(os.path.join(desktop_dir(), f"{APP_NAME}.lnk"), exe, target):
            created.append("桌面")
        sdir = os.path.join(start_menu_dir(), APP_NAME)
        os.makedirs(sdir, exist_ok=True)
        if _make_shortcut(os.path.join(sdir, f"{APP_NAME}.lnk"), exe, target):
            created.append("开始菜单")

    if progress:
        progress(98, "正在登记卸载信息")
    try:
        _write_registry(target, max(1, total_size // 1024))
    except OSError:
        pass

    with open(os.path.join(target, "install.json"), "w", encoding="utf-8") as f:
        json.dump({
            "app": APP_NAME,
            "version": APP_VERSION,
            "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "shortcuts": created,
        }, f, ensure_ascii=False, indent=2)

    if progress:
        progress(100, "安装完成")
    return True, target


# ----------------------------------------------------------------------
# 图形界面
# ----------------------------------------------------------------------
def run_gui(initial_dir: str) -> int:
    from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
    from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
    from PySide6.QtWidgets import (
        QApplication, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
        QLineEdit, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout,
        QWidget,
    )

    class Worker(QObject):
        progress = Signal(int, str)
        done = Signal(bool, str)

        def __init__(self, target: str, shortcuts: bool):
            super().__init__()
            self.target = target
            self.shortcuts = shortcuts

        def run(self):
            ok, msg = install(self.target, self.shortcuts,
                              lambda v, s: self.progress.emit(v, s))
            self.done.emit(ok, msg)

    class Setup(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(f"{APP_NAME} 安装程序")
            self.setFixedSize(720, 430)
            icon_path = resource("icon.ico")
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
            self._thread = None
            self._worker = None
            self.target = initial_dir

            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(0)
            root.addWidget(self._header())

            self.stack = QStackedWidget()
            self.stack.addWidget(self._page_install())
            self.stack.addWidget(self._page_progress())
            self.stack.addWidget(self._page_done())
            root.addWidget(self.stack, 1)
            root.addWidget(self._footer())
            QTimer.singleShot(0, self._center)

        def _center(self) -> None:
            geo = QApplication.primaryScreen().availableGeometry()
            x = geo.x() + max(0, (geo.width() - self.width()) // 2)
            y = geo.y() + max(0, (geo.height() - self.height()) // 2)
            self.move(x, y)

        # ---------- 顶部 ----------
        def _header(self) -> QWidget:
            w = QWidget()
            w.setFixedHeight(92)
            w.setStyleSheet("background:#0d1520;")
            lay = QHBoxLayout(w)
            lay.setContentsMargins(26, 16, 26, 16)
            icon_path = resource("icon.ico")
            if os.path.exists(icon_path):
                lab = QLabel()
                lab.setPixmap(QIcon(icon_path).pixmap(52, 52))
                lay.addWidget(lab)
            else:
                lay.addSpacing(52)
            box = QVBoxLayout()
            box.setSpacing(3)
            title = QLabel(APP_NAME)
            title.setStyleSheet("color:#ffffff;font-size:22px;font-weight:700;")
            sub = QLabel(f"安装程序  v{APP_VERSION}　·　双人分屏对战 / 单人闯关")
            sub.setStyleSheet("color:#8fa2b8;font-size:11px;")
            box.addWidget(title)
            box.addWidget(sub)
            lay.addSpacing(10)
            lay.addLayout(box)
            lay.addStretch(1)
            return w

        # ---------- 安装目录页 ----------
        def _page_install(self) -> QWidget:
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(26, 18, 26, 8)
            lay.setSpacing(10)

            tip = QLabel("安装位置")
            tip.setStyleSheet("color:#e6eef7;font-size:13px;font-weight:600;")
            lay.addWidget(tip)

            row = QHBoxLayout()
            self.path_edit = QLineEdit(self.target)
            self.path_edit.setFixedHeight(34)
            browse = QPushButton("浏览…")
            browse.setFixedSize(88, 34)
            browse.clicked.connect(self._browse)
            row.addWidget(self.path_edit, 1)
            row.addWidget(browse)
            lay.addLayout(row)

            hint = QLabel("建议安装到空间充足的磁盘；安装约需 120 MB，"
                          "请确保对该目录有写入权限。")
            hint.setStyleSheet("color:#7f90a6;font-size:11px;")
            lay.addWidget(hint)

            self.chk_desktop = QCheckBox("创建桌面快捷方式")
            self.chk_desktop.setChecked(True)
            lay.addWidget(self.chk_desktop)

            self.err = QLabel("")
            self.err.setWordWrap(True)
            self.err.setStyleSheet("color:#ff8a7a;font-size:11px;")
            lay.addWidget(self.err)
            lay.addStretch(1)
            return page

        # ---------- 进度页 ----------
        def _page_progress(self) -> QWidget:
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(26, 24, 26, 8)
            lay.setSpacing(14)
            self.prog_title = QLabel("正在安装…")
            self.prog_title.setStyleSheet("color:#e6eef7;font-size:14px;")
            lay.addWidget(self.prog_title)
            self.bar = QProgressBar()
            self.bar.setRange(0, 100)
            self.bar.setFixedHeight(20)
            self.bar.setTextVisible(True)
            lay.addWidget(self.bar)
            self.prog_sub = QLabel("")
            self.prog_sub.setStyleSheet("color:#8fa2b8;font-size:11px;")
            lay.addWidget(self.prog_sub)
            lay.addStretch(1)
            return page

        # ---------- 完成页 ----------
        def _page_done(self) -> QWidget:
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(26, 24, 26, 8)
            lay.setSpacing(10)
            self.done_title = QLabel("安装完成")
            self.done_title.setStyleSheet("color:#8ef2a0;font-size:19px;font-weight:700;")
            lay.addWidget(self.done_title)
            self.done_path = QLabel("")
            self.done_path.setWordWrap(True)
            self.done_path.setStyleSheet("color:#b9c8d8;font-size:11px;")
            lay.addWidget(self.done_path)
            self.chk_run = QCheckBox("完成后立即启动游戏")
            self.chk_run.setChecked(True)
            lay.addWidget(self.chk_run)
            lay.addStretch(1)
            return page

        # ---------- 底部按钮 ----------
        def _footer(self) -> QWidget:
            w = QWidget()
            w.setFixedHeight(70)
            w.setStyleSheet("background:#0d1520;")
            lay = QHBoxLayout(w)
            lay.setContentsMargins(26, 14, 26, 14)
            lay.setSpacing(10)
            self.btn_hint = QLabel("将安装到上方目录，点击右侧按钮继续")
            self.btn_hint.setStyleSheet("color:#6f8095;font-size:10px;")
            lay.addWidget(self.btn_hint)
            lay.addStretch(1)
            self.btn_cancel = QPushButton("退出")
            self.btn_cancel.setFixedSize(100, 36)
            self.btn_cancel.clicked.connect(self.close)
            self.btn_install = QPushButton("开始安装")
            self.btn_install.setFixedSize(140, 36)
            self.btn_install.setObjectName("primary")
            self.btn_install.clicked.connect(self._start)
            self.btn_open = QPushButton("打开安装目录")
            self.btn_open.setFixedSize(128, 36)
            self.btn_open.clicked.connect(self._open_dir)
            self.btn_open.hide()
            lay.addWidget(self.btn_cancel)
            lay.addWidget(self.btn_open)
            lay.addWidget(self.btn_install)
            return w

        # ---------- 行为 ----------
        def _browse(self):
            d = QFileDialog.getExistingDirectory(self, "选择安装目录", self.path_edit.text())
            if d:
                self.path_edit.setText(os.path.join(d, "TankWar"))

        def _start(self):
            target = self.path_edit.text().strip().strip('"')
            if not target:
                self.err.setText("请填写安装目录。")
                return
            if os.path.exists(target) and not os.access(target, os.W_OK):
                self.err.setText("该目录不可写入，请更换目录或使用管理员权限。")
                return
            self.err.setText("")
            self.target = target
            self.stack.setCurrentIndex(1)
            self.btn_install.hide()
            self.btn_cancel.setEnabled(False)
            self.btn_hint.setText("正在安装，请稍候…")
            self.bar.setValue(0)

            self._thread = QThread(self)
            self._worker = Worker(target, self.chk_desktop.isChecked())
            self._worker.moveToThread(self._thread)
            self._thread.started.connect(self._worker.run)
            self._worker.progress.connect(self._on_progress)
            self._worker.done.connect(self._on_done)
            self._thread.start()

        def _on_progress(self, value: int, text: str):
            self.bar.setValue(value)
            self.prog_sub.setText(text)

        def _on_done(self, ok: bool, msg: str):
            self._thread.quit()
            self._thread.wait(3000)
            self.btn_cancel.setEnabled(True)
            if not ok:
                self.stack.setCurrentIndex(0)
                self.btn_install.show()
                self.btn_install.setEnabled(True)
                self.btn_install.style().unpolish(self.btn_install)
                self.btn_install.style().polish(self.btn_install)
                self.btn_hint.setText("将安装到上方目录，点击右侧按钮继续")
                if "无法写入" in msg:
                    fallback = default_dir()
                    self.path_edit.setText(fallback)
                    self.target = fallback
                    self.err.setText(
                        f"该目录不可写入，已自动切换到默认目录：\n{fallback}\n"
                        "请再次点击「开始安装」。")
                else:
                    self.err.setText(msg)
                return
            self.done_path.setText(f"已安装到：{msg}")
            self.stack.setCurrentIndex(2)
            self.btn_cancel.hide()
            self.btn_open.show()
            self.btn_hint.setText("安装完成，可直接点击「完成」结束")
            self.btn_install.setText("完成")
            self.btn_install.show()
            self.btn_install.setEnabled(True)
            self.btn_install.style().unpolish(self.btn_install)
            self.btn_install.style().polish(self.btn_install)
            try:
                self.btn_install.clicked.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.btn_install.clicked.connect(self._finish)
            self.setWindowTitle(f"{APP_NAME} 安装完成")

        def _finish(self):
            if self.chk_run.isChecked():
                exe = os.path.join(self.target, EXE_NAME)
                if os.path.exists(exe):
                    subprocess.Popen([exe], cwd=self.target, close_fds=True)
            self.close()

        def _open_dir(self):
            os.startfile(self.target)

    app = QApplication(sys.argv)
    app.setStyleSheet("""
        * { font-family: 'Microsoft YaHei'; }
        QWidget { background:#111a26; color:#dbe6f2; }
        QLabel { background: transparent; }
        QLineEdit {
            background:#0b131c; border:1px solid #2a3a4d; border-radius:6px;
            padding:0 10px; color:#e8f1fa; font-size:12px;
        }
        QLineEdit:focus { border:1px solid #f2c14e; }
        QPushButton {
            background:#1a2634; border:1px solid #2f4054; border-radius:8px;
            color:#dbe6f2; font-size:12px;
        }
        QPushButton:hover { background:#223246; border-color:#4a6480; }
        QPushButton#primary {
            background:#f2c14e; border:none; color:#1a1408; font-weight:700;
        }
        QPushButton#primary:hover { background:#ffd066; }
        QPushButton:disabled { color:#5d6a78; background:#161f2b; }
        QCheckBox { font-size:12px; color:#c7d5e4; spacing:8px; }
        QProgressBar {
            background:#0b131c; border:1px solid #2a3a4d; border-radius:6px;
            text-align:center; color:#e8f1fa; font-size:11px;
        }
        QProgressBar::chunk { background:#f2c14e; border-radius:5px; }
    """)
    win = Setup()
    win.show()
    return app.exec()


def main() -> int:
    args = sys.argv[1:]
    silent = "--silent" in args
    no_shortcuts = "--no-shortcuts" in args
    target = default_dir()
    if "--dir" in args:
        i = args.index("--dir")
        if len(args) > i + 1:
            target = args[i + 1]

    if silent:
        ok, msg = install(target, not no_shortcuts)
        print(("安装成功：" if ok else "安装失败：") + msg)
        return 0 if ok else 1

    return run_gui(target)


if __name__ == "__main__":
    sys.exit(main())
