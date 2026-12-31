# -*- coding: utf-8 -*-
"""坦克大战 —— 全局常量、地块定义与主题配色"""

# ---------- 基本尺寸 ----------
CELL = 32
COLS = 40
ROWS = 20
WORLD_W = COLS * CELL          # 1280
WORLD_H = ROWS * CELL          # 640

WINDOW_W = 1360
WINDOW_H = 800
TOPBAR_H = 40
VIEW_W = 640                   # 双人分屏时单个视口宽度
VIEW_H = 640
VIEW_Y = 64

FPS = 60

# ---------- 方向 ----------
UP, RIGHT, DOWN, LEFT = 0, 1, 2, 3
DIRS = (UP, RIGHT, DOWN, LEFT)
DIR_VEC = ((0, -1), (1, 0), (0, 1), (-1, 0))
DIR_ANGLE = {UP: 0, RIGHT: 90, DOWN: 180, LEFT: 270}

# ---------- 地块类型 ----------
EMPTY, BRICK, STONE, STEEL, WATER, BUSH = 0, 1, 2, 3, 4, 5

# 每种可破坏墙体的层数（墙皮数量）；STEEL 不可破坏
TILE_LAYERS = {BRICK: 2, STONE: 3, STEEL: 0}
TANK_BLOCK = frozenset((BRICK, STONE, STEEL, WATER))
BULLET_BLOCK = frozenset((BRICK, STONE, STEEL))

# ---------- 玩法参数 ----------
MAX_POWER = 4                  # 子弹威力上限（可击穿墙皮层数）
TANK_SIZE = 26
TANK_SPEED = 112.0
ENEMY_SPEED = 92.0
BULLET_SPEED = 430.0
BASE_FIRE_CD = 0.58
MIN_FIRE_CD = 0.20
PLAYER_HP = 3

CAMPAIGN_ENEMIES = 20          # 单人闯关敌人总数
CAMPAIGN_MAX_ALIVE = 4
PVP_KILL_TARGET = 5
PVP_TIME_LIMIT = 180

POWERUP_INTERVAL = (6.0, 10.0)
POWERUP_LIFE = 18.0
POWERUP_MAX = 3

PLAYER_COLORS = {
    "p1": "#4eb3ff",
    "p1_dark": "#1d6fa8",
    "p2": "#ff7a4e",
    "p2_dark": "#b14420",
    "enemy": "#d9dde3",
    "enemy_dark": "#8b939e",
}

# ---------- 主题配色 ----------
THEMES = {
    "grass": dict(
        label="草原",
        ground1="#3b5a32", ground2="#36522d", detail="#4a6b3c",
        brick="#b06a3c", brick_dark="#79411f", brick_light="#d18a55",
        stone="#8f9199", stone_dark="#5f6169",
        steel="#a3adb9", steel_dark="#666f7b",
        water="#2f6f9e", water_light="#5aa0cf",
        bush="#2f6b39", bush_light="#46904f",
        accent="#f2c14e", frame="#1f2a1c",
    ),
    "desert": dict(
        label="沙漠",
        ground1="#6f5b3a", ground2="#665234", detail="#7f6c46",
        brick="#c08a52", brick_dark="#8a5c2d", brick_light="#dcab72",
        stone="#a89478", stone_dark="#77684f",
        steel="#a8a49a", steel_dark="#6f6b60",
        water="#2b7096", water_light="#4f9cc4",
        bush="#6f7c3c", bush_light="#8b9a4c",
        accent="#ffd166", frame="#2c2416",
    ),
    "snow": dict(
        label="雪原",
        ground1="#7d93a8", ground2="#748a9f", detail="#8ea4b8",
        brick="#8f6f5e", brick_dark="#634a3d", brick_light="#b08e7b",
        stone="#b7c2cd", stone_dark="#8795a3",
        steel="#98a4b1", steel_dark="#66727f",
        water="#3f7fa6", water_light="#6fb0d4",
        bush="#4f7a5c", bush_light="#6a9a76",
        accent="#9fe8ff", frame="#243039",
    ),
    "jungle": dict(
        label="雨林",
        ground1="#24452f", ground2="#1f3d29", detail="#2f5a3a",
        brick="#7a6a45", brick_dark="#514529", brick_light="#9c8a61",
        stone="#6f7a74", stone_dark="#4a534e",
        steel="#8d969a", steel_dark="#5c666a",
        water="#256b5e", water_light="#3f9181",
        bush="#1f5c33", bush_light="#2f8347",
        accent="#8ef2a0", frame="#12251a",
    ),
    "night": dict(
        label="暗夜",
        ground1="#232a3a", ground2="#1e2433", detail="#2c3446",
        brick="#6f5a6d", brick_dark="#463543", brick_light="#937a90",
        stone="#6b7385", stone_dark="#474e5e",
        steel="#7b8494", steel_dark="#4d5563",
        water="#284b78", water_light="#3d6ea6",
        bush="#24513c", bush_light="#327052",
        accent="#7fd1ff", frame="#131824",
    ),
    "volcanic": dict(
        label="火山",
        ground1="#382523", ground2="#2f1f1e", detail="#4a2e28",
        brick="#8a4a3a", brick_dark="#582c22", brick_light="#ad6650",
        stone="#6b5b57", stone_dark="#463a37",
        steel="#7a6a63", steel_dark="#4d423e",
        water="#c8471f", water_light="#f07a3a",
        bush="#4a3a22", bush_light="#6a5230",
        accent="#ff8a3d", frame="#1d1210",
    ),
}


def theme_of(scene_theme: str) -> dict:
    return THEMES.get(scene_theme, THEMES["grass"])
