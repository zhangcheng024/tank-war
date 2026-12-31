# -*- coding: utf-8 -*-
"""程序入口：正常启动 / 生成图标 / 自检"""
from __future__ import annotations

import os
import struct
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)


def export_icon(path: str) -> None:
    """把程序图标导出为 .ico（内部为多尺寸 PNG）。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QByteArray
    from PySide6.QtWidgets import QApplication

    from tankwar.app import app_icon

    QApplication(sys.argv[:1])
    sizes = (16, 32, 48, 64, 128, 256)
    pngs: list[bytes] = []
    for s in sizes:
        pm = app_icon(s).pixmap(s, s)
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QBuffer.WriteOnly)
        pm.save(buf, "PNG")
        pngs.append(bytes(ba))

    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, data in zip(sizes, pngs):
        dim = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(header + entries + b"".join(pngs))


def run_selftest(outdir: str) -> int:
    """截图自检（使用系统字体渲染，若已设置 QT_QPA_PLATFORM 则沿用）。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
    os.makedirs(outdir, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from tankwar.app import GameWindow
    from tankwar.config import BRICK, COLS, ROWS
    from tankwar.entities import Bullet, Tank
    from tankwar.scenes import SCENES, build_grid

    app = QApplication(sys.argv[:1])
    win = GameWindow()
    win.show()
    app.processEvents()
    log: list[str] = []

    def snap(name: str) -> None:
        win.update()
        app.processEvents()
        win.grab().save(os.path.join(outdir, name))

    # 1. 菜单
    snap("01_menu.png")
    # 2. 选图
    win._go_select("pvp")
    snap("02_select.png")
    # 3. 双人对战
    win.selected_id = 13
    win._start_game()
    for i in range(300):
        inp = {"p1": {"dir": (i // 40) % 4, "fire": i % 8 == 0},
               "p2": {"dir": (i // 35 + 2) % 4, "fire": i % 9 == 0}}
        win.world.update(1 / 60, inp)
    win._update_cams(1 / 60)
    snap("03_pvp.png")
    log.append(f"PvP: 子弹 {len(win.world.bullets)}，比分 {win.world.kills}")

    # 4. 墙体分层伤害验证
    grid = build_grid(SCENES[12])
    target = None
    for r in range(ROWS):
        for c in range(COLS):
            if grid[r][c].kind == BRICK and grid[r][c].max_hp == 2:
                target = (c, r)
                break
        if target:
            break
    if target:
        c, r = target
        dummy = Tank("p1", 0, 0)
        dummy.power = 1
        win.world.grid = grid
        win.world.grid_version += 1
        b1 = Bullet(c * 32 + 16, r * 32 + 16, 0, dummy)
        win.world._bullet_hit_wall(b1)
        hp_after_1 = grid[r][c].hp
        dummy.power = 2
        b2 = Bullet(c * 32 + 16, r * 32 + 16, 0, dummy)
        win.world._bullet_hit_wall(b2)
        log.append(f"砖墙伤害: 1 级后剩余层 {hp_after_1}，2 级后地块类型 {grid[r][c].kind}")
    else:
        log.append("砖墙伤害: 未找到测试目标")

    # 5. 单人闯关
    win.mode = "campaign"
    win.selected_id = 27
    win._start_game()
    for i in range(1800):
        inp = {"p1": {"dir": None if i % 50 < 14 else (i // 50) % 4,
                      "fire": i % 6 == 0}}
        win.world.update(1 / 60, inp)
    win._update_cams(1 / 60)
    snap("04_campaign.png")
    w = win.world
    log.append(f"闯关: 已投放 {w.spawned}/20，击毁 {w.enemy_killed}，"
               f"存活敌人 {sum(1 for e in w.enemies if e.alive)}，生命 {w.lives}，"
               f"状态 over={w.over}")

    # 6. 暂停 / 结算
    win.overlay = "pause"
    snap("05_pause.png")
    w.over = True
    w.result = "victory"
    win.overlay = "result"
    snap("06_result.png")

    # 7. 30 张地图均能生成
    bad = []
    for s in SCENES:
        g = build_grid(s)
        if len(g) != ROWS or any(len(row) != COLS for row in g):
            bad.append(s.id)
    log.append(f"场景生成: {len(SCENES)} 张，异常 {bad if bad else '无'}")
    log.append("OK")

    with open(os.path.join(outdir, "selftest.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log))
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--export-icon" in args:
        i = args.index("--export-icon")
        export_icon(args[i + 1] if len(args) > i + 1 else "icon.ico")
        return 0
    if "--selftest" in args:
        i = args.index("--selftest")
        out = args[i + 1] if len(args) > i + 1 else "selftest_out"
        return run_selftest(out)

    from PySide6.QtWidgets import QApplication

    from tankwar.app import GameWindow

    app = QApplication(sys.argv)
    win = GameWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
