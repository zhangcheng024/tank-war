# -*- coding: utf-8 -*-
"""世界渲染：地图缓存、坦克、子弹、道具与特效"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
    QPixmap, QRadialGradient,
)

from .config import (
    BRICK, BUSH, CELL, COLS, EMPTY, ROWS, STEEL, STONE, TANK_SIZE, WATER,
    WORLD_H, WORLD_W, DIR_ANGLE, theme_of,
)
from .entities import Particle
from .scenes import Scene, Tile, build_grid

BULLET_COLORS = {1: "#ffe17a", 2: "#ffb347", 3: "#ff7a5c", 4: "#7fe4ff"}


def ui_font(size: int, bold: bool = False) -> QFont:
    f = QFont("Microsoft YaHei", size)
    f.setBold(bold)
    return f


def color(hexstr: str, alpha: int = 255) -> QColor:
    c = QColor(hexstr)
    c.setAlpha(alpha)
    return c


_thumbnail_cache: dict[str, QPixmap] = {}


def scene_thumbnail(scene: Scene, scale: int = 4) -> QPixmap:
    """1 像素 = 1 格的地图缩略图，再放大到指定倍率。"""
    key = f"{scene.id}:{scale}"
    if key in _thumbnail_cache:
        return _thumbnail_cache[key]
    g = build_grid(scene)
    th = theme_of(scene.theme)
    base = QPixmap(COLS, ROWS)
    base.fill(QColor(th["ground1"]))
    p = QPainter(base)
    colors = {
        BRICK: QColor(th["brick"]),
        STONE: QColor(th["stone"]),
        STEEL: QColor(th["steel"]),
        WATER: QColor(th["water"]),
        BUSH: QColor(th["bush"]),
    }
    for r in range(ROWS):
        for c in range(COLS):
            t = g[r][c]
            if t.kind in colors:
                p.fillRect(c, r, 1, 1, colors[t.kind])
    p.end()
    pm = base.scaled(COLS * scale, ROWS * scale, Qt.IgnoreAspectRatio, Qt.FastTransformation)
    _thumbnail_cache[key] = pm
    return pm


class WorldRenderer:
    """负责绘制单个战场的可见区域"""

    def __init__(self):
        self._static: QPixmap | None = None
        self._version = -1
        self._scene_id = -1

    # ------------------------------------------------------------------
    def _build_static(self, world) -> QPixmap:
        scene = world.scene
        th = theme_of(scene.theme)
        pm = QPixmap(WORLD_W, WORLD_H)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        # 地面
        p.fillRect(0, 0, WORLD_W, WORLD_H, QColor(th["ground1"]))
        for r in range(ROWS):
            for c in range(COLS):
                if (c + r) % 2 == 0:
                    p.fillRect(c * CELL, r * CELL, CELL, CELL, color(th["ground2"]))
        # 地面纹理斑块
        import random as _r
        rng = _r.Random(scene.seed + 99)
        p.setPen(Qt.NoPen)
        for _ in range(140):
            x = rng.uniform(0, WORLD_W)
            y = rng.uniform(0, WORLD_H)
            s = rng.uniform(3, 9)
            c = QColor(th["detail"])
            c.setAlpha(rng.randint(25, 60))
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), s, s * 0.6)

        # 墙体
        for r in range(ROWS):
            for c in range(COLS):
                t = world.grid[r][c]
                if t.kind == EMPTY:
                    continue
                rect = QRectF(c * CELL, r * CELL, CELL, CELL)
                self._draw_tile(p, rect, t, th, rng)
        p.end()
        return pm

    # ------------------------------------------------------------------
    def _draw_tile(self, p: QPainter, rect: QRectF, t: Tile, th: dict, rng) -> None:
        pad = 0.5
        area = rect.adjusted(pad, pad, -pad, -pad)
        if t.kind == WATER:
            p.fillRect(area, QColor(th["water"]))
            p.setPen(QPen(color(th["water_light"], 120), 1))
            for i in range(3):
                y = area.top() + 6 + i * 9
                p.drawLine(QPointF(area.left() + 4, y), QPointF(area.right() - 4, y))
            p.setPen(Qt.NoPen)
            return
        if t.kind == BUSH:
            p.fillRect(area, QColor(th["bush"]))
            p.setBrush(color(th["bush_light"], 180))
            p.setPen(Qt.NoPen)
            for i in range(5):
                x = area.left() + 5 + (i * 7) % 22
                y = area.top() + 6 + (i * 11) % 20
                p.drawEllipse(QPointF(x, y), 6, 6)
            return
        if t.kind == STEEL:
            grad = QLinearGradient(area.topLeft(), area.bottomRight())
            grad.setColorAt(0, QColor(th["steel"]))
            grad.setColorAt(1, QColor(th["steel_dark"]))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(color("#000000", 70), 1))
            p.drawRect(area.adjusted(0.5, 0.5, -0.5, -0.5))
            p.setBrush(color("#e8edf2", 170))
            p.setPen(Qt.NoPen)
            for dx, dy in ((6, 6), (26, 6), (6, 26), (26, 26)):
                p.drawEllipse(QPointF(area.left() + dx, area.top() + dy), 1.8, 1.8)
            return

        # 可破坏墙体：绘制剩余层（外层先破损，内层保留）
        base = th["brick"] if t.kind == BRICK else th["stone"]
        dark = th["brick_dark"] if t.kind == BRICK else th["stone_dark"]
        light = th["brick_light"] if t.kind == BRICK else th["stone"]
        layers = max(1, t.max_hp)
        for k in range(layers - t.hp, layers):
            inset = k * 2.4
            r = area.adjusted(inset, inset, -inset, -inset)
            grad = QLinearGradient(r.topLeft(), r.bottomRight())
            grad.setColorAt(0, QColor(light if k == layers - 1 else base))
            grad.setColorAt(1, QColor(dark if k == layers - 1 else base))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(color("#000000", 80), 1))
            p.drawRect(r.adjusted(0.5, 0.5, -0.5, -0.5))
        # 砖缝 / 石纹
        if t.kind == BRICK and t.hp == t.max_hp:
            p.setPen(QPen(color("#000000", 60), 1))
            p.drawLine(QPointF(area.left() + 1, area.center().y()),
                       QPointF(area.right() - 1, area.center().y()))
        # 破损裂纹
        if t.hp < t.max_hp:
            p.setPen(QPen(color("#000000", 120), 1))
            p.drawLine(QPointF(area.left() + 6, area.top() + 8),
                       QPointF(area.center().x(), area.center().y() + 3))
            p.drawLine(QPointF(area.center().x(), area.center().y() + 3),
                       QPointF(area.right() - 7, area.bottom() - 6))

    # ------------------------------------------------------------------
    def draw(self, p: QPainter, world, target: QRectF, camera_x: float,
             local_team: str | None = None) -> None:
        if self._static is None or self._version != world.grid_version \
                or self._scene_id != world.scene.id:
            self._static = self._build_static(world)
            self._version = world.grid_version
            self._scene_id = world.scene.id

        p.save()
        p.setClipRect(target)
        p.setRenderHint(QPainter.Antialiasing, True)

        if target.width() >= WORLD_W - 1:
            p.drawPixmap(target.toRect(), self._static)
            sx = 0.0
        else:
            src = QRectF(camera_x, 0, target.width(), WORLD_H)
            p.drawPixmap(target, self._static, src)
            sx = camera_x

        p.translate(target.topLeft() - QPointF(sx, 0))

        # 道具
        for pu in world.powerups:
            self._draw_powerup(p, pu)

        # 坦克
        for t in world.all_tanks():
            if t.alive:
                self._draw_tank(p, t)
            elif t.is_player and t.respawn_timer > 0 and t.respawn_timer < 1.2:
                self._draw_respawn_marker(p, t)

        # 子弹
        for b in world.bullets:
            self._draw_bullet(p, b)

        # 粒子
        for part in world.particles:
            self._draw_particle(p, part)

        # 灌木覆盖层
        self._draw_bushes(p, world)

        p.restore()

    # ------------------------------------------------------------------
    def _draw_bushes(self, p: QPainter, world) -> None:
        th = theme_of(world.scene.theme)
        p.setPen(Qt.NoPen)
        for r in range(ROWS):
            for c in range(COLS):
                if world.grid[r][c].kind != BUSH:
                    continue
                x, y = c * CELL, r * CELL
                p.setBrush(color(th["bush"], 200))
                p.drawEllipse(QPointF(x + 16, y + 17), 16, 16)
                p.setBrush(color(th["bush_light"], 150))
                p.drawEllipse(QPointF(x + 11, y + 12), 8, 7)
                p.drawEllipse(QPointF(x + 22, y + 21), 7, 6)

    # ------------------------------------------------------------------
    def _draw_tank(self, p: QPainter, t) -> None:
        p.save()
        p.translate(t.x, t.y)
        # 阴影
        p.setPen(Qt.NoPen)
        p.setBrush(color("#000000", 60))
        p.drawEllipse(QPointF(1.5, 3.5), 15, 12)
        p.rotate(DIR_ANGLE[t.dir])

        body = QColor(t.color)
        dark = QColor(t.dark_color)
        w = TANK_SIZE

        # 履带
        p.setBrush(dark)
        p.drawRoundedRect(QRectF(-w / 2, -w / 2, 6.5, w), 2.5, 2.5)
        p.drawRoundedRect(QRectF(w / 2 - 6.5, -w / 2, 6.5, w), 2.5, 2.5)
        p.setBrush(color("#000000", 90))
        offset = int(t.tread * 26) % 6
        for i in range(4):
            y = -w / 2 + 2 + i * 6 + offset
            if y > w / 2 - 3:
                continue
            p.drawRect(QRectF(-w / 2 + 1, y, 4.5, 2))
            p.drawRect(QRectF(w / 2 - 5.5, y, 4.5, 2))

        # 车身
        grad = QLinearGradient(QPointF(-w / 2, -w / 2), QPointF(w / 2, w / 2))
        grad.setColorAt(0, body.lighter(125))
        grad.setColorAt(1, dark)
        p.setBrush(QBrush(grad))
        p.setPen(QPen(color("#000000", 110), 1.2))
        p.drawRoundedRect(QRectF(-w / 2 + 5.5, -w / 2 + 1, w - 11, w - 2), 4, 4)

        # 炮管
        p.setBrush(dark.darker(115))
        p.setPen(QPen(color("#000000", 90), 1))
        p.drawRoundedRect(QRectF(-2.6, -w / 2 - 9, 5.2, 16), 2, 2)

        # 炮塔
        p.setBrush(dark.lighter(115))
        p.drawEllipse(QPointF(0, 1), 7.6, 7.6)
        p.setBrush(body.lighter(140))
        p.drawEllipse(QPointF(0, 1), 4.4, 4.4)
        p.setPen(Qt.NoPen)
        p.setBrush(color("#ffffff", 120))
        p.drawEllipse(QPointF(-1.6, -0.6), 2.0, 2.0)
        p.restore()

        # 无敌护盾
        if t.invuln > 0:
            alpha = 90 + int(60 * math.sin(t.invuln * 14))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color("#9be7ff", alpha), 2))
            p.drawEllipse(QPointF(t.x, t.y), 19, 19)

        # 血条（玩家 / 多血量）
        if t.is_player or t.hp > 1:
            total = max(t.max_hp, 1)
            bw = 30
            x = t.x - bw / 2
            y = t.y - TANK_SIZE / 2 - 10
            p.setPen(Qt.NoPen)
            p.setBrush(color("#000000", 140))
            p.drawRoundedRect(QRectF(x - 1, y - 1, bw + 2, 5), 2, 2)
            p.setBrush(color("#6ee7a0"))
            p.drawRoundedRect(QRectF(x, y, bw * max(0, t.hp) / total, 3), 1.5, 1.5)

        # 名称
        if t.is_player:
            p.setPen(color("#ffffff", 210))
            p.setFont(ui_font(9, True))
            p.drawText(QRectF(t.x - 24, t.y - TANK_SIZE / 2 - 30, 48, 14),
                       Qt.AlignCenter, t.name)

    # ------------------------------------------------------------------
    def _draw_respawn_marker(self, p: QPainter, t) -> None:
        k = 1 - t.respawn_timer / 1.2
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color(t.color, 200), 2))
        p.drawEllipse(QPointF(t.x, t.y), 8 + 16 * k, 8 + 16 * k)
        p.setPen(color("#ffffff", 200))
        p.setFont(ui_font(10, True))
        p.drawText(QRectF(t.x - 30, t.y - 10, 60, 20), Qt.AlignCenter,
                   f"{t.respawn_timer:.1f}s")

    # ------------------------------------------------------------------
    def _draw_bullet(self, p: QPainter, b) -> None:
        c = QColor(BULLET_COLORS.get(b.power, "#ffe17a"))
        glow = QRadialGradient(QPointF(b.x, b.y), 12)
        glow.setColorAt(0, QColor(c.red(), c.green(), c.blue(), 160))
        glow.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(b.x, b.y), 12, 12)
        p.setBrush(c.lighter(130))
        p.drawEllipse(QPointF(b.x, b.y), 3.6, 3.6)
        # 拖尾
        d = ((0, -1), (1, 0), (0, 1), (-1, 0))[b.dir]
        p.setPen(QPen(color(c.lighter(120).name(), 120), 3))
        p.drawLine(QPointF(b.x, b.y),
                   QPointF(b.x - d[0] * 14, b.y - d[1] * 14))

    # ------------------------------------------------------------------
    def _draw_powerup(self, p: QPainter, pu) -> None:
        k = pu.pulse()
        if pu.ttl < 4.0 and int(pu.ttl * 6) % 2 == 0:
            return
        color_map = {"power": "#ff6b5c", "rapid": "#ffd166", "shield": "#63d2ff"}
        label = {"power": "弹", "rapid": "速", "shield": "甲"}
        c = QColor(color_map[pu.kind])
        glow = QRadialGradient(QPointF(pu.x, pu.y), 22 + k * 4)
        glow.setColorAt(0, QColor(c.red(), c.green(), c.blue(), 120))
        glow.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(pu.x, pu.y), 22 + k * 4, 22 + k * 4)

        r = QRectF(pu.x - 11, pu.y - 11, 22, 22)
        p.setBrush(color("#10151f", 235))
        p.setPen(QPen(c, 2))
        p.drawRoundedRect(r, 5, 5)
        p.setPen(c.lighter(130))
        p.setFont(ui_font(10, True))
        p.drawText(r, Qt.AlignCenter, label[pu.kind])

    # ------------------------------------------------------------------
    def _draw_particle(self, p: QPainter, part: Particle) -> None:
        k = max(0.0, part.life / part.max_life)
        if part.kind == "ring":
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color("#ffffff", int(220 * k)), 2))
            r = 6 + (1 - k) * 30
            p.drawEllipse(QPointF(part.x, part.y), r, r)
            return
        c = QColor(part.color)
        c.setAlpha(int(255 * k))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(part.x, part.y), part.size * (0.5 + k), part.size * (0.5 + k))
