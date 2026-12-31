# -*- coding: utf-8 -*-
"""30 张内置场景的地图生成"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .config import (
    BRICK, BUSH, CELL, COLS, DOWN, EMPTY, LEFT, RIGHT, ROWS, STONE, STEEL,
    TILE_LAYERS, UP, WATER, WORLD_H, WORLD_W,
)


class Tile:
    """一个地图格子；可破坏墙体带层数。"""

    __slots__ = ("kind", "hp", "max_hp")

    def __init__(self, kind: int = EMPTY, hp: int | None = None):
        self.kind = kind
        if hp is None:
            hp = TILE_LAYERS.get(kind, 0)
        self.max_hp = hp
        self.hp = hp


@dataclass(frozen=True)
class Scene:
    id: int
    name: str
    theme: str
    style: str
    difficulty: int
    desc: str
    seed: int = field(default=0)

    @property
    def key(self) -> str:
        return f"scene_{self.id:02d}"


SCENES: list[Scene] = [
    Scene(1, "新兵训练营", "grass", "open", 1, "视野开阔，零散砖墙适合熟悉操作", 1101),
    Scene(2, "翠谷前线", "grass", "blocks", 1, "方块掩体交错，注意侧翼", 1102),
    Scene(3, "白桦林场", "grass", "maze", 2, "密林走廊，拐角处最危险", 1103),
    Scene(4, "断墙哨站", "grass", "ruins", 2, "残缺石墙，弹道难以预测", 1104),
    Scene(5, "河湾要塞", "grass", "fortress", 3, "四条水道割裂战场", 1105),
    Scene(6, "金黄沙丘", "desert", "open", 1, "一望无际，速度就是生命", 2201),
    Scene(7, "落日峡谷", "desert", "cross", 2, "十字峡谷，中路是绞肉机", 2202),
    Scene(8, "蝎子营地", "desert", "blocks", 2, "营地帐篷间的短兵相接", 2203),
    Scene(9, "流沙遗迹", "desert", "ruins", 3, "风化遗迹中布满厚石墙", 2204),
    Scene(10, "金字塔阵", "desert", "maze", 3, "对称的通道结构，考验走位", 2205),
    Scene(11, "冰封荒原", "snow", "open", 1, "冰面湿滑，掩体稀少", 3301),
    Scene(12, "极光雪岭", "snow", "blocks", 2, "雪岭方块阵，步步为营", 3302),
    Scene(13, "白鲸港口", "snow", "water", 3, "集装箱与海水将战场切分", 3303),
    Scene(14, "冰川裂缝", "snow", "maze", 3, "狭长冰缝，一发入魂", 3304),
    Scene(15, "冻土堡垒", "snow", "fortress", 4, "双层堡垒，攻守兼备", 3305),
    Scene(16, "雨林深径", "jungle", "maze", 2, "藤蔓遮蔽视线，灌木丛生", 4401),
    Scene(17, "藤蔓遗迹", "jungle", "ruins", 2, "石柱与断壁构成的迷局", 4402),
    Scene(18, "沼泽洼地", "jungle", "water", 3, "沼泽泥潭挡住去路", 4403),
    Scene(19, "树冠迷宫", "jungle", "maze", 4, "高墙深巷，转角遇敌", 4404),
    Scene(20, "萤火营地", "jungle", "blocks", 3, "灌木与营房间的拉锯战", 4405),
    Scene(21, "午夜街巷", "night", "street", 2, "街区道路笔直，适合正面对枪", 5501),
    Scene(22, "霓虹广场", "night", "arena", 3, "中心竞技场，钢墙环绕", 5502),
    Scene(23, "暗影工厂", "night", "street", 4, "厂房与管道交错", 5503),
    Scene(24, "月光天台", "night", "blocks", 3, "楼顶天台，边缘即绝境", 5504),
    Scene(25, "黑曜石阵", "night", "maze", 4, "漆黑石墙，只余轮廓", 5505),
    Scene(26, "熔炉车间", "volcanic", "street", 3, "高温车间，钢墙林立", 6601),
    Scene(27, "火山口", "volcanic", "arena", 4, "熔岩环绕的斗兽场", 6602),
    Scene(28, "熔岩裂谷", "volcanic", "maze", 5, "岩浆河道两岸对峙", 6603),
    Scene(29, "钢铁熔城", "volcanic", "fortress", 5, "钢铁堡垒，层层设防", 6604),
    Scene(30, "终极熔心", "volcanic", "chaos", 5, "全图厚墙与熔岩，只为冠军而生", 6605),
]

HALF = COLS // 2


def scene_by_id(sid: int) -> Scene:
    for s in SCENES:
        if s.id == sid:
            return s
    return SCENES[0]


def _blank() -> list[list[Tile]]:
    return [[Tile(EMPTY) for _ in range(COLS)] for _ in range(ROWS)]


def build_grid(scene: Scene) -> list[list[Tile]]:
    """依据场景设定生成对称地图（左右镜像，保证双人对战公平）。"""
    rng = random.Random(scene.seed)
    g = _blank()

    def put(c: int, r: int, kind: int) -> None:
        if 0 <= c < HALF and 0 <= r < ROWS:
            g[r][c] = Tile(kind)

    def rect(c0: int, r0: int, w: int, h: int, kind: int) -> None:
        for r in range(r0, r0 + h):
            for c in range(c0, c0 + w):
                put(c, r, kind)

    style = scene.style

    if style == "open":
        for _ in range(rng.randint(9, 13)):
            c, r = rng.randint(1, HALF - 3), rng.randint(1, ROWS - 3)
            if rng.random() < 0.7:
                rect(c, r, rng.choice((2, 3)), rng.choice((1, 2)), BRICK)
            else:
                rect(c, r, 1, rng.choice((2, 3)), STONE)
        for _ in range(rng.randint(4, 6)):
            c, r = rng.randint(2, HALF - 3), rng.randint(2, ROWS - 3)
            rect(c, r, 1, 1, BUSH)

    elif style == "blocks":
        for r0 in range(2, ROWS - 3, 4):
            for c0 in range(2, HALF - 3, 4):
                if rng.random() < 0.78:
                    rect(c0, r0, rng.choice((2, 3)), 2,
                         STONE if rng.random() < 0.3 else BRICK)
        for _ in range(5):
            put(rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2), BUSH)

    elif style == "maze":
        for r in range(1, ROWS - 1, 3):
            gap = rng.randint(1, HALF - 2)
            for c in range(0, HALF):
                if abs(c - gap) > 1:
                    put(c, r, BRICK if rng.random() < 0.8 else STONE)
        for c in range(3, HALF - 1, 5):
            gap = rng.randint(1, ROWS - 2)
            for r in range(1, ROWS - 1):
                if abs(r - gap) > 1 and rng.random() < 0.72:
                    kind = STONE if rng.random() < 0.22 else BRICK
                    g[r][c] = Tile(kind)

    elif style == "ruins":
        for _ in range(26):
            c, r = rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2)
            kind = STONE if rng.random() < 0.45 else BRICK
            put(c, r, kind)
            if rng.random() < 0.5:
                put(c + 1 if rng.random() < 0.5 else c, r + 1, kind)
        for _ in range(6):
            put(rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2), BUSH)

    elif style == "fortress":
        # 两个对称的方型堡垒
        for (bc, br) in ((2, 2), (2, ROWS - 7)):
            rect(bc, br, 5, 5, STONE)
            rect(bc + 1, br + 1, 3, 3, EMPTY)
            put(bc + 2, br, BRICK)
            put(bc + 2, br + 4, BRICK)
        rect(9, ROWS // 2 - 1, 2, 2, STEEL)
        for _ in range(8):
            rect(rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2),
                 1, rng.choice((2, 3)), BRICK)
        rect(HALF - 2, 3, 1, 2, BUSH)
        rect(HALF - 2, ROWS - 5, 1, 2, BUSH)

    elif style == "cross":
        for c in range(3, HALF):
            for r in range(ROWS // 2 - 1, ROWS // 2 + 1):
                if not (6 <= c <= 9):
                    put(c, r, BRICK if rng.random() < 0.9 else STONE)
        for r in range(3, ROWS - 3):
            for c in range(HALF // 2, HALF // 2 + 2):
                if not (ROWS // 2 - 2 <= r <= ROWS // 2 + 2):
                    put(c, r, STONE if rng.random() < 0.5 else BRICK)
        for _ in range(5):
            rect(rng.randint(1, HALF - 3), rng.randint(1, ROWS - 3), 2, 1, BUSH)

    elif style == "water":
        # 河道 + 桥
        band = rng.choice((6, 7, 8))
        for r in range(0, ROWS):
            for c in range(band, band + 3):
                put(c, r, WATER)
        for br in (2, ROWS // 2 - 1, ROWS - 5):
            rect(band, br, 3, 2, EMPTY)
        for _ in range(12):
            c, r = rng.randint(1, HALF - 3), rng.randint(1, ROWS - 2)
            if abs(c - band) > 1:
                rect(c, r, rng.choice((2, 3)), 1, BRICK)
        for _ in range(6):
            c, r = rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2)
            if abs(c - band) > 2:
                put(c, r, BUSH)

    elif style == "street":
        # 城市街区：4x3 建筑块，中间留出十字马路
        for r0 in (2, 7, 12):
            for c0 in (3, 9, 15):
                if c0 + 3 > HALF:
                    break
                key = rng.random()
                rect(c0, r0, 3, 3, STONE if key < 0.35 else BRICK)
                if key > 0.8:
                    put(c0 + 1, r0 + 1, STEEL)
        for _ in range(4):
            put(rng.randint(1, HALF - 2), rng.randint(1, ROWS - 2), BUSH)

    elif style == "arena":
        cc, cr = HALF // 2, ROWS // 2
        for c in range(cc - 4, cc + 4):
            for r in range(cr - 3, cr + 4):
                on_ring = c in (cc - 4, cc + 3) or r in (cr - 3, cr + 3)
                if on_ring and not (c == cc and r == cr - 3) and not (c == cc and r == cr + 3):
                    put(c, r, STONE)
        put(cc - 1, cr - 1, STEEL)
        put(cc - 1, cr + 1, STEEL)
        for _ in range(7):
            rect(rng.randint(1, HALF - 3), rng.randint(1, ROWS - 3), 2, 2, BRICK)

    else:  # chaos
        for _ in range(30):
            c, r = rng.randint(1, HALF - 3), rng.randint(1, ROWS - 3)
            kind = rng.choices((BRICK, STONE, STEEL), (0.55, 0.35, 0.1))[0]
            rect(c, r, rng.choice((1, 2, 3)), rng.choice((1, 2)), kind)
        for _ in range(4):
            put(rng.randint(2, HALF - 3), rng.randint(2, ROWS - 3), BUSH)
        for _ in range(3):
            rect(rng.randint(3, HALF - 4), rng.randint(3, ROWS - 4), 1, 1, WATER)

    # 左侧 2 列做一条纵向道路，避免出生点被堵
    for r in range(ROWS):
        put(0, r, EMPTY)
        put(1, r, EMPTY)

    _mirror(g)
    _clear_spawn(g, PVP_SPAWN_1)
    _clear_spawn(g, PVP_SPAWN_2)
    return g


def _mirror(g: list[list[Tile]]) -> None:
    for r in range(ROWS):
        for c in range(HALF):
            src = g[r][c]
            g[r][COLS - 1 - c] = Tile(src.kind, src.hp if src.kind in TILE_LAYERS else None)


def _clear_spawn(g: list[list[Tile]], cell: tuple[int, int]) -> None:
    c0, r0 = cell
    for r in range(max(0, r0 - 2), min(ROWS, r0 + 3)):
        for c in range(max(0, c0 - 2), min(COLS, c0 + 3)):
            g[r][c] = Tile(EMPTY)


# 出生点（格子坐标）
PVP_SPAWN_1 = (2, ROWS // 2)
PVP_SPAWN_2 = (COLS - 3, ROWS // 2)
CAMPAIGN_SPAWN = (3, ROWS // 2)


def cell_center(cell: tuple[int, int]) -> tuple[float, float]:
    return (cell[0] * CELL + CELL / 2, cell[1] * CELL + CELL / 2)


def free_cells(g: list[list[Tile]], avoid: set[tuple[int, int]] | None = None,
               margin: int = 1) -> list[tuple[int, int]]:
    avoid = avoid or set()
    out = []
    for r in range(margin, ROWS - margin):
        for c in range(margin, COLS - margin):
            if g[r][c].kind != EMPTY:
                continue
            if (c, r) in avoid:
                continue
            out.append((c, r))
    return out


def clamp_world(x: float, y: float) -> tuple[float, float]:
    return (max(0.0, min(WORLD_W, x)), max(0.0, min(WORLD_H, y)))
