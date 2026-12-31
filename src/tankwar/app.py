# -*- coding: utf-8 -*-
"""窗口、界面状态机与输入处理"""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush, QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

from .config import (
    MAX_POWER, TOPBAR_H, VIEW_H, VIEW_W, VIEW_Y, WINDOW_H, WINDOW_W, WORLD_W,
)
from .render import WorldRenderer, scene_thumbnail, ui_font
from .scenes import SCENES, Scene, scene_by_id
from .world import World

ACCENT = "#f2c14e"
ACCENT_DIM = "#8a6d2a"
PANEL = QColor(12, 18, 27, 232)
TEXT_DIM = QColor(150, 166, 186)

P1_DIR_KEYS = {Qt.Key_W: 0, Qt.Key_D: 1, Qt.Key_S: 2, Qt.Key_A: 3}
P2_DIR_KEYS = {Qt.Key_Up: 0, Qt.Key_Right: 1, Qt.Key_Down: 2, Qt.Key_Left: 3}
P1_FIRE_KEYS = (Qt.Key_Space, Qt.Key_J)
P2_FIRE_KEYS = (Qt.Key_Return, Qt.Key_Enter, Qt.Key_0, Qt.Key_K)


def rgba(hexstr: str, alpha: int) -> QColor:
    c = QColor(hexstr)
    c.setAlpha(alpha)
    return c


def app_icon(size: int = 256) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0c1420"))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.18, size * 0.18)
    p.setPen(QPen(QColor(255, 255, 255, 18), max(1.0, size / 96)))
    step = size / 8
    for i in range(1, 8):
        p.drawLine(QPointF(i * step, 0), QPointF(i * step, size))
        p.drawLine(QPointF(0, i * step), QPointF(size, i * step))
    p.translate(size / 2, size / 2)
    s = size / 64.0
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1d6fa8"))
    p.drawRoundedRect(QRectF(-22 * s, -22 * s, 10 * s, 44 * s), 3 * s, 3 * s)
    p.drawRoundedRect(QRectF(12 * s, -22 * s, 10 * s, 44 * s), 3 * s, 3 * s)
    grad = QLinearGradient(QPointF(-16 * s, -20 * s), QPointF(16 * s, 20 * s))
    grad.setColorAt(0, QColor("#7fd1ff"))
    grad.setColorAt(1, QColor("#2b7fbe"))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(QRectF(-14 * s, -20 * s, 28 * s, 40 * s), 6 * s, 6 * s)
    p.setBrush(QColor("#0f4a74"))
    p.drawRoundedRect(QRectF(-4 * s, -32 * s, 8 * s, 22 * s), 3 * s, 3 * s)
    p.setBrush(QColor("#3aa0dd"))
    p.drawEllipse(QPointF(0, 1 * s), 10 * s, 10 * s)
    p.setBrush(QColor("#d9f2ff"))
    p.drawEllipse(QPointF(0, 1 * s), 5 * s, 5 * s)
    p.end()
    return QIcon(pm)


class GameWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("坦克大战 · Tank Battle")
        self.setFixedSize(WINDOW_W, WINDOW_H)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setWindowIcon(app_icon())

        self.screen = "menu"
        self.mode = "pvp"
        self.selected_id = SCENES[0].id
        self.world: World | None = None
        self.renderer = WorldRenderer()
        self.overlay: str | None = None

        self.key_seq = {}
        self.seq = 0
        self.mouse = QPointF(-100, -100)
        self.hover_card = -1

        self.anim = 0.0
        self.preview_idx = 0
        self.preview_timer = 0.0
        self.cam = {"p1": 0.0, "p2": 0.0}
        self.hint = ""
        self.hint_timer = 0.0
        self.last = time.perf_counter()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(int(1000 / 60))

    # ==================================================================
    # 主循环
    # ==================================================================
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        self.anim += dt
        self.preview_timer += dt
        if self.preview_timer > 3.0:
            self.preview_timer = 0.0
            self.preview_idx = (self.preview_idx + 1) % len(SCENES)

        if self.hint_timer > 0:
            self.hint_timer -= dt
            if self.hint_timer <= 0:
                self.hint = ""

        if self.screen == "play" and self.overlay is None and self.world:
            self.world.update(dt, self._read_inputs())
            self._update_cams(dt)
            if self.world.hint:
                self.hint = self.world.hint
                self.hint_timer = 2.2
                self.world.hint = ""
            if self.world.over:
                self.overlay = "result"
                self.keys_clear()
        self.update()

    def _read_inputs(self) -> dict:
        inp = {
            "p1": {"dir": self._dir_of(P1_DIR_KEYS),
                   "fire": any(k in self.key_seq for k in P1_FIRE_KEYS)},
        }
        if self.world and self.world.mode == "pvp":
            inp["p2"] = {"dir": self._dir_of(P2_DIR_KEYS),
                         "fire": any(k in self.key_seq for k in P2_FIRE_KEYS)}
        return inp

    def _dir_of(self, mapping: dict) -> int | None:
        best, seq = None, -1
        for k, d in mapping.items():
            if k in self.key_seq and self.key_seq[k] > seq:
                best, seq = d, self.key_seq[k]
        return best

    def keys_clear(self) -> None:
        self.key_seq.clear()

    def _update_cams(self, dt: float) -> None:
        w = self.world
        if not w:
            return
        if w.mode == "pvp":
            max_x = WORLD_W - VIEW_W
            for team, tank in (("p1", w.p1), ("p2", w.p2)):
                if not tank:
                    continue
                target = min(max(tank.x - VIEW_W / 2, 0.0), max_x)
                self.cam[team] += (target - self.cam[team]) * min(1.0, dt * 6.5)
        else:
            self.cam["p1"] = 0.0

    # ==================================================================
    # 输入
    # ==================================================================
    def keyPressEvent(self, e) -> None:
        k = e.key()
        if k == Qt.Key_Escape:
            self._on_escape()
            return
        if self.screen == "play" and self.overlay is None:
            self.seq += 1
            self.key_seq[k] = self.seq
            return
        if self.screen == "select" and k in (Qt.Key_Return, Qt.Key_Enter):
            self._start_game()
            return
        if self.screen == "menu" and k in (Qt.Key_1, Qt.Key_2):
            self._go_select("campaign" if k == Qt.Key_1 else "pvp")
            return

    def keyReleaseEvent(self, e) -> None:
        self.key_seq.pop(e.key(), None)

    def _on_escape(self) -> None:
        if self.screen == "play":
            if self.overlay == "pause":
                self.overlay = None
            elif self.overlay == "result":
                self._back_to_menu()
            else:
                self.overlay = "pause"
                self.keys_clear()
        elif self.screen in ("select", "help"):
            self.screen = "menu"
            self.overlay = None
        self.update()

    def mouseMoveEvent(self, e) -> None:
        self.mouse = e.position()
        idx = self._card_at(self.mouse)
        self.hover_card = -1 if idx is None else idx
        hover_btn = any(b["rect"].contains(self.mouse) for b in self._active_buttons())
        self.setCursor(Qt.PointingHandCursor if hover_btn or self.hover_card >= 0
                       else Qt.ArrowCursor)

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        pos = e.position()
        for b in self._active_buttons():
            if b["rect"].contains(pos):
                self._dispatch(b["action"])
                return
        if self.screen == "select":
            idx = self._card_at(pos)
            if idx is not None:
                self.selected_id = SCENES[idx].id

    def mouseDoubleClickEvent(self, e) -> None:
        if self.screen == "select" and self._card_at(e.position()) is not None:
            self._start_game()

    # ==================================================================
    # 动作
    # ==================================================================
    def _go_select(self, mode: str) -> None:
        self.mode = mode
        self.screen = "select"
        self.overlay = None
        self.keys_clear()
        self.update()

    def _start_game(self) -> None:
        scene = scene_by_id(self.selected_id)
        self.world = World(scene, self.mode)
        self.renderer = WorldRenderer()
        self.screen = "play"
        self.overlay = None
        self.cam = {"p1": 0.0, "p2": float(WORLD_W - VIEW_W)}
        self.hint = ""
        self.keys_clear()
        self.last = time.perf_counter()
        self.update()

    def _back_to_menu(self) -> None:
        self.screen = "menu"
        self.overlay = None
        self.world = None
        self.keys_clear()
        self.update()

    def _dispatch(self, action: str) -> None:
        if action == "quit":
            QApplication.instance().quit()
        elif action == "campaign":
            self._go_select("campaign")
        elif action == "pvp":
            self._go_select("pvp")
        elif action == "help":
            self.screen = "help"
            self.overlay = None
        elif action == "back":
            self._back_to_menu()
        elif action == "start":
            self._start_game()
        elif action == "random":
            self.selected_id = random.choice(SCENES).id
            self._start_game()
        elif action in ("resume",):
            self.overlay = None
            self.last = time.perf_counter()
        elif action == "restart":
            self._start_game()
        elif action == "reselect":
            self._go_select(self.mode)

    # ==================================================================
    # 按钮与布局
    # ==================================================================
    def _menu_buttons(self) -> list[dict]:
        labels = [("单人闯关", "campaign", "primary"),
                  ("双人对战", "pvp", "primary"),
                  ("操作说明", "help", "ghost"),
                  ("退出游戏", "quit", "ghost")]
        out = []
        for i, (label, act, kind) in enumerate(labels):
            out.append({"rect": QRectF(90, 268 + i * 74, 320, 58),
                        "label": label, "action": act, "kind": kind})
        return out

    def _select_buttons(self) -> list[dict]:
        return [
            {"rect": QRectF(918, 738, 110, 46), "label": "返回", "action": "back", "kind": "ghost"},
            {"rect": QRectF(1040, 738, 130, 46), "label": "随机场景", "action": "random", "kind": "ghost"},
            {"rect": QRectF(1182, 738, 150, 46), "label": "开始战斗", "action": "start", "kind": "primary"},
        ]

    def _help_buttons(self) -> list[dict]:
        return [{"rect": QRectF(590, 640, 180, 48), "label": "返回主菜单",
                 "action": "back", "kind": "primary"}]

    def _overlay_buttons(self) -> list[dict]:
        if self.overlay == "pause":
            items = [("继续战斗", "resume", "primary"),
                     ("重新开始", "restart", "ghost"),
                     ("返回主菜单", "back", "ghost")]
        else:
            items = [("再来一局", "restart", "primary"),
                     ("更换场景", "reselect", "ghost"),
                     ("返回主菜单", "back", "ghost")]
        w, h, gap = 160, 48, 16
        total = len(items) * w + (len(items) - 1) * gap
        x0 = (WINDOW_W - total) / 2
        y = 470
        return [{"rect": QRectF(x0 + i * (w + gap), y, w, h),
                 "label": label, "action": act, "kind": kind}
                for i, (label, act, kind) in enumerate(items)]

    def _active_buttons(self) -> list[dict]:
        if self.screen == "play" and self.overlay:
            return self._overlay_buttons()
        if self.screen == "menu":
            return self._menu_buttons()
        if self.screen == "select":
            return self._select_buttons()
        if self.screen == "help":
            return self._help_buttons()
        return []

    def _card_rect(self, i: int) -> QRectF:
        col, row = i % 6, i // 6
        return QRectF(45 + col * 214, 86 + row * 130, 200, 118)

    def _card_at(self, pos, silent: bool = False):
        for i in range(len(SCENES)):
            if self._card_rect(i).contains(pos):
                return i
        return None
    # ==================================================================
    # 绘制入口
    # ==================================================================
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        self._paint_bg(p)
        if self.screen == "menu":
            self._paint_menu(p)
        elif self.screen == "select":
            self._paint_select(p)
        elif self.screen == "help":
            self._paint_help(p)
        elif self.screen == "play":
            self._paint_play(p)
        if self.screen == "play" and self.overlay:
            self._paint_overlay(p)

    def _paint_bg(self, p: QPainter) -> None:
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0, QColor("#101a26"))
        grad.setColorAt(1, QColor("#060a10"))
        p.fillRect(self.rect(), grad)
        p.setPen(QPen(QColor(255, 255, 255, 7), 1))
        off = int(self.anim * 10) % 64
        x = -64 + off
        while x < WINDOW_W + 64:
            p.drawLine(QPointF(x, 0), QPointF(x, WINDOW_H))
            x += 64
        y = -64 + off
        while y < WINDOW_H + 64:
            p.drawLine(QPointF(0, y), QPointF(WINDOW_W, y))
            y += 64
        glow = QRadialGradient(QPointF(1050, 120), 620)
        glow.setColorAt(0, QColor(64, 132, 200, 42))
        glow.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(self.rect(), QBrush(glow))

    def _draw_button(self, p: QPainter, b: dict) -> None:
        hover = b["rect"].contains(self.mouse)
        r = b["rect"]
        if b["kind"] == "primary":
            base = QColor(ACCENT)
            if hover:
                base = base.lighter(112)
            grad = QLinearGradient(r.topLeft(), r.bottomLeft())
            grad.setColorAt(0, base.lighter(108))
            grad.setColorAt(1, base.darker(108))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(rgba("#ffe9a8", 120), 1.5))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QColor("#1a1408"))
            p.setFont(ui_font(13, True))
        else:
            p.setBrush(QColor(255, 255, 255, 18 if hover else 10))
            p.setPen(QPen(rgba("#ffffff", 70 if hover else 40), 1.4))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QColor("#dbe6f2") if hover else QColor("#a9b7c8"))
            p.setFont(ui_font(12, True))
        p.drawText(r, Qt.AlignCenter, b["label"])

    # ==================================================================
    # 主菜单
    # ==================================================================
    def _paint_menu(self, p: QPainter) -> None:
        p.setPen(QColor("#ffffff"))
        p.setFont(ui_font(50, True))
        p.drawText(QRectF(88, 92, 640, 74), Qt.AlignLeft | Qt.AlignVCenter, "坦克大战")
        p.setPen(QColor(ACCENT))
        p.setFont(ui_font(12, True))
        p.drawText(QRectF(92, 172, 520, 24), Qt.AlignLeft,
                   "TANK BATTLE  ·  30 张战场  ·  双人分屏对战")
        p.setPen(QPen(QColor(ACCENT), 3))
        p.drawLine(QPointF(92, 206), QPointF(232, 206))

        for b in self._menu_buttons():
            self._draw_button(p, b)

        p.setPen(TEXT_DIM)
        p.setFont(ui_font(10))
        p.drawText(QRectF(90, 588, 460, 22), Qt.AlignLeft,
                   "P1：WASD 移动 / 空格开火　　P2：方向键移动 / 回车开火")
        p.drawText(QRectF(90, 612, 480, 22), Qt.AlignLeft,
                   "普通炮弹只能打掉一层墙皮，拾取强化道具后可击穿更多层")
        p.setPen(QColor(255, 255, 255, 70))
        p.drawText(QRectF(90, 748, 600, 20), Qt.AlignLeft, "v1.0.0　按 1 / 2 快速进入对应模式")

        self._paint_preview(p)

    def _paint_preview(self, p: QPainter) -> None:
        scene = SCENES[self.preview_idx]
        card = QRectF(716, 128, 566, 500)
        p.setBrush(PANEL)
        p.setPen(QPen(QColor(255, 255, 255, 24), 1))
        p.drawRoundedRect(card, 16, 16)

        p.setPen(QColor(255, 255, 255, 110))
        p.setFont(ui_font(10, True))
        p.drawText(QRectF(card.left() + 22, card.top() + 14, 200, 18), Qt.AlignLeft,
                   "战场预览 / BATTLEFIELD")

        thumb = scene_thumbnail(scene, 4)
        tr = QRectF(card.left() + 22, card.top() + 44, card.width() - 44,
                    (card.width() - 44) / 2)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawPixmap(tr, thumb, QRectF(thumb.rect()))
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(ACCENT), 1.6))
        p.drawRect(tr)
        # 四角装饰
        p.setPen(QPen(QColor(ACCENT), 3))
        for cx, cy, dx, dy in ((tr.left(), tr.top(), 1, 1), (tr.right(), tr.top(), -1, 1),
                               (tr.left(), tr.bottom(), 1, -1), (tr.right(), tr.bottom(), -1, -1)):
            p.drawLine(QPointF(cx, cy), QPointF(cx + dx * 16, cy))
            p.drawLine(QPointF(cx, cy), QPointF(cx, cy + dy * 16))

        y = tr.bottom() + 24
        p.setPen(QColor("#ffffff"))
        p.setFont(ui_font(19, True))
        p.drawText(QRectF(tr.left(), y, 320, 30), Qt.AlignLeft, scene.name)
        p.setPen(QColor(ACCENT))
        p.setFont(ui_font(11, True))
        p.drawText(QRectF(tr.left() + 330, y + 5, 200, 24), Qt.AlignRight,
                   "★" * scene.difficulty + "☆" * (5 - scene.difficulty))
        p.setPen(TEXT_DIM)
        p.setFont(ui_font(10))
        p.drawText(QRectF(tr.left(), y + 34, tr.width(), 44),
                   Qt.TextWordWrap, scene.desc)

        # 模式说明
        by = y + 92
        items = [("单人闯关", "随机刷新 20 辆敌方坦克，清场即胜利"),
                 ("双人对战", "左右分屏，先拿下 5 次击杀者胜")]
        for i, (t1, t2) in enumerate(items):
            yy = by + i * 40
            p.setBrush(QColor(255, 255, 255, 16))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(tr.left(), yy, tr.width(), 36), 8, 8)
            p.setPen(QColor("#dfe9f4"))
            p.setFont(ui_font(10, True))
            p.drawText(QRectF(tr.left() + 14, yy, 88, 36), Qt.AlignLeft | Qt.AlignVCenter, t1)
            p.setPen(QColor(160, 176, 194))
            p.setFont(ui_font(9))
            p.drawText(QRectF(tr.left() + 100, yy, tr.width() - 112, 36),
                       Qt.AlignLeft | Qt.AlignVCenter, t2)

    # ==================================================================
    # 选择战场
    # ==================================================================
    def _paint_select(self, p: QPainter) -> None:
        p.setPen(QColor("#ffffff"))
        p.setFont(ui_font(24, True))
        p.drawText(QRectF(45, 24, 420, 40), Qt.AlignLeft | Qt.AlignVCenter, "选择战场")
        p.setPen(TEXT_DIM)
        p.setFont(ui_font(10))
        p.drawText(QRectF(210, 34, 620, 24), Qt.AlignLeft,
                   f"共 {len(SCENES)} 个内置场景 · 左右对称保证公平")
        chip = "单人闯关" if self.mode == "campaign" else "双人对战"
        cr = QRectF(1210, 28, 105, 30)
        p.setBrush(QColor(ACCENT))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(cr, 15, 15)
        p.setPen(QColor("#1a1408"))
        p.setFont(ui_font(10, True))
        p.drawText(cr, Qt.AlignCenter, chip)

        for i, scene in enumerate(SCENES):
            self._paint_card(p, i, scene)

        sel = scene_by_id(self.selected_id)
        p.setPen(QColor("#e8f0f8"))
        p.setFont(ui_font(11, True))
        p.drawText(QRectF(45, 744, 300, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   f"已选：{sel.id:02d} {sel.name}")
        p.setPen(TEXT_DIM)
        p.setFont(ui_font(9))
        p.drawText(QRectF(45, 766, 760, 20), Qt.AlignLeft,
                   f"{sel.desc}　·　难度 {'★' * sel.difficulty}")

        for b in self._select_buttons():
            self._draw_button(p, b)

    def _paint_card(self, p: QPainter, i: int, scene: Scene) -> None:
        r = self._card_rect(i)
        selected = scene.id == self.selected_id
        hovered = i == self.hover_card
        p.setBrush(QColor(18, 26, 38, 235 if selected else 200))
        p.setPen(QPen(QColor(ACCENT), 2 if selected else 1))
        if not selected:
            p.setPen(QPen(rgba("#ffffff", 36 if hovered else 22), 1))
        p.drawRoundedRect(r, 10, 10)

        thumb = scene_thumbnail(scene, 4)
        tr = QRectF(r.left() + 10, r.top() + 8, r.width() - 20, 80)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawPixmap(tr, thumb, QRectF(thumb.rect()))
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        p.setPen(QColor(ACCENT) if selected else QColor(160, 176, 194))
        p.setFont(ui_font(9, True))
        p.drawText(QRectF(r.left() + 10, r.top() + 92, 40, 18), Qt.AlignLeft,
                   f"{scene.id:02d}")
        p.setPen(QColor("#ffffff") if selected else QColor(214, 224, 236))
        p.setFont(ui_font(10, True))
        p.drawText(QRectF(r.left() + 38, r.top() + 92, r.width() - 48, 18),
                   Qt.AlignLeft, scene.name)
        p.setPen(QColor(ACCENT))
        p.setFont(ui_font(8))
        p.drawText(QRectF(r.left() + 10, r.top() + 112, r.width() - 20, 16),
                   Qt.AlignRight, "★" * scene.difficulty)

    # ==================================================================
    # 操作说明
    # ==================================================================
    def _paint_help(self, p: QPainter) -> None:
        p.setPen(QColor("#ffffff"))
        p.setFont(ui_font(26, True))
        p.drawText(QRectF(0, 60, WINDOW_W, 44), Qt.AlignCenter, "操作说明")

        rows = [
            ("玩家 1", "W / A / S / D 移动，空格 或 J 开火"),
            ("玩家 2", "↑ ↓ ← → 移动，回车 或 小键盘 0 开火"),
            ("暂停", "ESC 打开 / 关闭暂停面板"),
            ("墙体", "砖墙 2 层、石墙 3 层、钢墙无法破坏"),
            ("强化", "拾取「弹」提升威力和穿透层数，最高 4 级"),
            ("道具", "「速」提高射速，「甲」恢复并提升装甲"),
            ("单人", "总共产出 20 辆敌方坦克，全部击毁即通关"),
            ("双人", "左右分屏，先达到 5 次击杀的一方获胜"),
        ]
        panel = QRectF(280, 128, 800, 470)
        p.setBrush(PANEL)
        p.setPen(QPen(rgba("#ffffff", 26), 1))
        p.drawRoundedRect(panel, 14, 14)
        for i, (k, v) in enumerate(rows):
            y = panel.top() + 30 + i * 54
            p.setBrush(QColor(255, 255, 255, 16))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(panel.left() + 26, y, 90, 34), 8, 8)
            p.setPen(QColor(ACCENT))
            p.setFont(ui_font(10, True))
            p.drawText(QRectF(panel.left() + 26, y, 90, 34), Qt.AlignCenter, k)
            p.setPen(QColor("#dbe6f2"))
            p.setFont(ui_font(10))
            p.drawText(QRectF(panel.left() + 136, y, 620, 34),
                       Qt.AlignLeft | Qt.AlignVCenter, v)

        for b in self._help_buttons():
            self._draw_button(p, b)

    # ==================================================================
    # 战斗
    # ==================================================================
    def _paint_play(self, p: QPainter) -> None:
        w = self.world
        if not w:
            return
        self._paint_topbar(p, w)

        if w.mode == "pvp":
            r1 = QRectF(16, VIEW_Y, VIEW_W, VIEW_H)
            r2 = QRectF(704, VIEW_Y, VIEW_W, VIEW_H)
            self.renderer.draw(p, w, r1, self.cam["p1"], "p1")
            self.renderer.draw(p, w, r2, self.cam["p2"], "p2")
            self._paint_view_frame(p, r1, "#4eb3ff")
            self._paint_view_frame(p, r2, "#ff7a4e")
            self._paint_hud(p, w, w.p1, r1)
            self._paint_hud(p, w, w.p2, r2)
            p.setPen(QColor(255, 255, 255, 90))
            p.setFont(ui_font(13, True))
            p.drawText(QRectF(656, 360, 48, 30), Qt.AlignCenter, "VS")
            p.setPen(QColor(255, 255, 255, 55))
            p.setFont(ui_font(8, True))
            p.drawText(QRectF(16, 708, 640, 18), Qt.AlignRight, "P1 视角")
            p.drawText(QRectF(704, 708, 640, 18), Qt.AlignLeft, "P2 视角")
        else:
            r = QRectF(40, VIEW_Y, 1280, 640)
            self.renderer.draw(p, w, r, 0.0, "p1")
            self._paint_view_frame(p, r, "#4eb3ff")
            self._paint_hud(p, w, w.p1, r)

        self._paint_hint(p)

    def _paint_topbar(self, p: QPainter, w: World) -> None:
        p.fillRect(QRectF(0, 0, WINDOW_W, TOPBAR_H), QColor(8, 12, 19, 240))
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.drawLine(QPointF(0, TOPBAR_H), QPointF(WINDOW_W, TOPBAR_H))

        chip = "单人闯关" if w.mode == "campaign" else "双人对战"
        p.setBrush(QColor(ACCENT))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(16, 9, 84, 22), 11, 11)
        p.setPen(QColor("#1a1408"))
        p.setFont(ui_font(9, True))
        p.drawText(QRectF(16, 9, 84, 22), Qt.AlignCenter, chip)

        p.setPen(QColor("#dfe9f4"))
        p.setFont(ui_font(11, True))
        p.drawText(QRectF(114, 9, 420, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{w.scene.id:02d} · {w.scene.name}")

        if w.mode == "campaign":
            p.setPen(QColor("#cfe0f0"))
            p.setFont(ui_font(11, True))
            p.drawText(QRectF(880, 9, 220, 22), Qt.AlignRight | Qt.AlignVCenter,
                       f"敌军剩余 {w.remaining_enemies()} / {w.enemy_total}")
            p.drawText(QRectF(1100, 9, 140, 22), Qt.AlignRight | Qt.AlignVCenter,
                       f"生命 × {max(0, w.lives)}")
        else:
            tl = w.time_left()
            p.setPen(QColor("#ffffff"))
            p.setFont(ui_font(13, True))
            p.drawText(QRectF(620, 8, 120, 24), Qt.AlignCenter,
                       f"{tl // 60:02d}:{tl % 60:02d}")
        p.setPen(QColor(255, 255, 255, 70))
        p.setFont(ui_font(9))
        p.drawText(QRectF(1250, 11, 96, 20), Qt.AlignRight, "ESC 暂停")

    def _paint_view_frame(self, p: QPainter, r: QRectF, col: str) -> None:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rgba(col, 70), 1.5))
        p.drawRect(r)

    def _paint_hud(self, p: QPainter, w: World, tank, r: QRectF) -> None:
        strip = QRectF(r.left(), r.top(), r.width(), 44)
        p.fillRect(strip, QColor(6, 10, 16, 190))
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.drawLine(strip.bottomLeft(), strip.bottomRight())

        badge = QRectF(strip.left() + 10, strip.top() + 11, 42, 22)
        p.setBrush(QColor(tank.color))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(badge, 6, 6)
        p.setPen(QColor("#08121c"))
        p.setFont(ui_font(9, True))
        p.drawText(badge, Qt.AlignCenter, tank.name)

        # 生命
        hp_x = badge.right() + 12
        p.setPen(Qt.NoPen)
        for i in range(5):
            on = tank.alive and i < tank.hp
            p.setBrush(QColor("#6ee7a0") if on else QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF(hp_x + i * 12, strip.top() + 17, 9, 9), 2, 2)

        # 威力
        pw_x = hp_x + 5 * 12 + 14
        p.setPen(QColor(255, 255, 255, 120))
        p.setFont(ui_font(8, True))
        p.drawText(QRectF(pw_x, strip.top() + 13, 30, 16), Qt.AlignLeft, "威力")
        p.setPen(Qt.NoPen)
        for i in range(MAX_POWER):
            on = tank.alive and i < tank.power
            c = QColor("#ffe17a") if i == 0 else QColor("#ffb347") if i == 1 else \
                QColor("#ff7a5c") if i == 2 else QColor("#7fe4ff")
            p.setBrush(c if on else QColor(255, 255, 255, 26))
            p.drawRoundedRect(QRectF(pw_x + 34 + i * 11, strip.top() + 17, 8, 9), 2, 2)

        # 战绩
        p.setPen(QColor("#e6eef7"))
        p.setFont(ui_font(10, True))
        if w.mode == "pvp":
            kills = w.kills[tank.team]
            p.drawText(QRectF(strip.right() - 118, strip.top() + 12, 108, 20),
                       Qt.AlignRight,
                       f"击杀 {kills} / 5")
        else:
            p.drawText(QRectF(strip.right() - 150, strip.top() + 12, 140, 20),
                       Qt.AlignRight,
                       f"击毁 {w.enemy_killed} / {w.enemy_total}")

    def _paint_hint(self, p: QPainter) -> None:
        if not self.hint:
            return
        alpha = min(1.0, self.hint_timer / 0.4)
        r = QRectF(WINDOW_W / 2 - 220, 730, 440, 34)
        p.setBrush(QColor(12, 18, 27, int(200 * alpha)))
        p.setPen(QPen(rgba(ACCENT, int(140 * alpha)), 1))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(rgba("#ffe9a8", int(240 * alpha)))
        p.setFont(ui_font(10, True))
        p.drawText(r, Qt.AlignCenter, self.hint)

    # ==================================================================
    # 暂停 / 结算
    # ==================================================================
    def _paint_overlay(self, p: QPainter) -> None:
        w = self.world
        if not w:
            return
        p.fillRect(self.rect(), QColor(4, 7, 12, 205))
        panel = QRectF(400, 190, 560, 380)
        p.setBrush(QColor(14, 21, 31, 246))
        p.setPen(QPen(rgba("#ffffff", 30), 1))
        p.drawRoundedRect(panel, 16, 16)
        p.setPen(QPen(QColor(ACCENT), 2))
        p.drawLine(QPointF(panel.left() + 30, panel.top() + 86),
                   QPointF(panel.right() - 30, panel.top() + 86))

        if self.overlay == "pause":
            title, sub = "战斗暂停", f"{w.scene.id:02d} · {w.scene.name}"
        else:
            title, sub = self._result_title(w), self._result_sub(w)

        p.setPen(QColor("#ffffff"))
        p.setFont(ui_font(30, True))
        p.drawText(QRectF(panel.left(), panel.top() + 24, panel.width(), 44),
                   Qt.AlignCenter, title)

        if self.overlay == "pause":
            lines = ["P1：WASD 移动　空格 / J 开火",
                     "P2：方向键移动　回车 / 数字 0 开火"]
            if w.mode == "campaign":
                lines.append(f"进度：击毁 {w.enemy_killed} / {w.enemy_total}"
                             f"　剩余生命 {max(0, w.lives)}")
            else:
                lines.append(f"比分：P1 {w.kills['p1']} : {w.kills['p2']} P2")
            p.setPen(QColor(198, 212, 226))
            p.setFont(ui_font(10))
            for i, line in enumerate(lines):
                p.drawText(QRectF(panel.left() + 40, panel.top() + 148 + i * 30,
                                  panel.width() - 80, 24),
                           Qt.AlignCenter, line)
        else:
            p.setPen(TEXT_DIM)
            p.setFont(ui_font(10))
            p.drawText(QRectF(panel.left(), panel.top() + 98, panel.width(), 120),
                       Qt.AlignHCenter | Qt.TextWordWrap, sub)

        for b in self._overlay_buttons():
            self._draw_button(p, b)

    def _result_title(self, w: World) -> str:
        if w.mode == "campaign":
            return "闯关成功！" if w.result == "victory" else "闯关失败"
        if w.result == "p1":
            return "玩家 1 获胜"
        if w.result == "p2":
            return "玩家 2 获胜"
        return "平局"

    def _result_sub(self, w: World) -> str:
        mins, secs = divmod(int(w.elapsed), 60)
        if w.mode == "campaign":
            return (f"共击毁 {w.enemy_killed} / {w.enemy_total} 辆敌方坦克\n"
                    f"用时 {mins:02d}:{secs:02d}　剩余生命 {max(0, w.lives)}")
        return (f"比分　P1 {w.kills['p1']} : {w.kills['p2']} P2\n"
                f"本局用时 {mins:02d}:{secs:02d}")
