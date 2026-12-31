# -*- coding: utf-8 -*-
"""坦克、子弹、强化道具、粒子等实体"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QRectF

from .config import (
    BASE_FIRE_CD, BULLET_SPEED, ENEMY_SPEED, MAX_POWER, MIN_FIRE_CD,
    PLAYER_COLORS, PLAYER_HP, TANK_SIZE, TANK_SPEED,
)


class Tank:
    def __init__(self, team: str, x: float, y: float, *, is_player: bool = True):
        self.team = team
        self.x = x
        self.y = y
        self.dir = 0
        self.is_player = is_player
        self.alive = True
        self.moving = False
        self.tread = 0.0
        self.fire_cd = 0.0
        self.power = 1
        self.rapid = 0
        self.speed_bonus = 0.0
        self.shield = 0.0
        self.invuln = 0.0
        self.respawn_timer = 0.0
        self.spawn_fx = 0.0
        self.hp = PLAYER_HP if is_player else 1
        self.max_hp = self.hp
        self.name = team.upper()
        # AI 状态
        self.ai_timer = 0.0
        self.ai_dir_timer = 0.0
        self.last_pos = (x, y)

    # ---------- 几何 ----------
    def rect(self) -> QRectF:
        h = TANK_SIZE / 2
        return QRectF(self.x - h, self.y - h, TANK_SIZE, TANK_SIZE)

    def center(self) -> tuple[float, float]:
        return self.x, self.y

    @property
    def color(self) -> str:
        return PLAYER_COLORS.get(self.team, "#d9dde3")

    @property
    def dark_color(self) -> str:
        return PLAYER_COLORS.get(self.team + "_dark", "#8b939e")

    @property
    def speed(self) -> float:
        base = TANK_SPEED if self.is_player else ENEMY_SPEED
        return base * (1.0 + self.speed_bonus)

    @property
    def fire_interval(self) -> float:
        return max(MIN_FIRE_CD, BASE_FIRE_CD - 0.12 * self.rapid)

    def reset_to(self, x: float, y: float, hp: int) -> None:
        self.x, self.y = x, y
        self.hp = hp
        self.max_hp = hp
        self.alive = True
        self.power = 1
        self.rapid = 0
        self.speed_bonus = 0.0
        self.shield = 0.0
        self.invuln = 2.0
        self.spawn_fx = 0.5
        self.fire_cd = 0.35
        self.moving = False

    def muzzle(self, offset: float = 18.0) -> tuple[float, float]:
        d = ((0, -1), (1, 0), (0, 1), (-1, 0))[self.dir]
        return self.x + d[0] * offset, self.y + d[1] * offset


class Bullet:
    __slots__ = ("x", "y", "dir", "power", "owner", "team", "alive", "age", "speed")

    def __init__(self, x: float, y: float, direction: int, owner: Tank):
        self.x = x
        self.y = y
        self.dir = direction
        self.power = owner.power
        self.owner = owner
        self.team = owner.team
        self.alive = True
        self.age = 0.0
        self.speed = BULLET_SPEED

    def rect(self) -> QRectF:
        return QRectF(self.x - 4.5, self.y - 4.5, 9, 9)


class PowerUp:
    __slots__ = ("x", "y", "kind", "ttl", "age", "taken")

    KINDS = ("power", "rapid", "shield")

    def __init__(self, x: float, y: float, kind: str):
        self.x = x
        self.y = y
        self.kind = kind
        self.ttl = 18.0
        self.age = 0.0
        self.taken = False

    def rect(self) -> QRectF:
        return QRectF(self.x - 13, self.y - 13, 26, 26)

    def pulse(self) -> float:
        return 0.5 + 0.5 * math.sin(self.age * 5.0)


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "kind")

    def __init__(self, x, y, vx, vy, life, size, color, kind="spark"):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
        self.size = size
        self.color = color
        self.kind = kind


def make_explosion(x: float, y: float, scale: float = 1.0,
                   color: str = "#ffd166") -> list[Particle]:
    ps: list[Particle] = []
    rng = random.Random()
    n = int(16 * scale)
    for _ in range(n):
        a = rng.random() * math.tau
        sp = rng.uniform(40, 190) * scale
        ps.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                           rng.uniform(0.25, 0.6), rng.uniform(2, 5),
                           rng.choice((color, "#ffffff", "#ff8a3d")), "spark"))
    ps.append(Particle(x, y, 0, 0, 0.35, 8, "#ffffff", "ring"))
    return ps


def make_spark(x: float, y: float, direction: int) -> list[Particle]:
    rng = random.Random()
    d = ((0, -1), (1, 0), (0, 1), (-1, 0))[direction]
    ps = []
    for _ in range(6):
        ps.append(Particle(x, y,
                           d[0] * rng.uniform(30, 90) + rng.uniform(-40, 40),
                           d[1] * rng.uniform(30, 90) + rng.uniform(-40, 40),
                           rng.uniform(0.1, 0.25), rng.uniform(1.5, 3),
                           "#ffe6a6", "spark"))
    return ps
