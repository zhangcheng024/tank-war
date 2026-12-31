# -*- coding: utf-8 -*-
"""战斗世界：物理、AI、道具与胜负判定"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QRectF

from .config import (
    BULLET_BLOCK, CAMPAIGN_MAX_ALIVE, CELL, COLS, MAX_POWER, PLAYER_HP,
    PVP_KILL_TARGET, PVP_TIME_LIMIT, ROWS, STEEL, TANK_BLOCK, TANK_SIZE,
    WORLD_H, WORLD_W,
)
from .entities import (
    Bullet, Particle, PowerUp, Tank, make_explosion, make_spark,
)
from .scenes import (
    CAMPAIGN_SPAWN, PVP_SPAWN_1, PVP_SPAWN_2, Scene, build_grid, cell_center,
)

DIR_VEC = ((0, -1), (1, 0), (0, 1), (-1, 0))


class World:
    """一局对战（双人分屏或单人闯关）"""

    def __init__(self, scene: Scene, mode: str):
        self.scene = scene
        self.mode = mode                       # 'pvp' | 'campaign'
        self.grid = build_grid(scene)
        self.grid_version = 0
        self.rng = random.Random(scene.seed * 17 + 5)

        self.p1 = Tank("p1", *cell_center(PVP_SPAWN_1 if mode == "pvp" else CAMPAIGN_SPAWN))
        self.p1.name = "P1"
        self.p2 = None
        if mode == "pvp":
            self.p2 = Tank("p2", *cell_center(PVP_SPAWN_2))
            self.p2.name = "P2"

        self.enemies: list[Tank] = []
        self.bullets: list[Bullet] = []
        self.powerups: list[PowerUp] = []
        self.particles: list[Particle] = []

        self.elapsed = 0.0
        self.over = False
        self.result: str | None = None
        self.shake = 0.0
        self.hint = ""

        # 双人
        self.kills = {"p1": 0, "p2": 0}
        # 单人
        self.lives = 3
        self.enemy_total = 20
        self.enemy_killed = 0
        self.spawned = 0
        self.spawn_timer = 1.2
        self.pu_timer = self.rng.uniform(3.0, 5.0)

        for t in (self.p1, self.p2):
            if t:
                t.invuln = 1.2
                t.spawn_fx = 0.5

    # ------------------------------------------------------------------
    # 基础查询
    # ------------------------------------------------------------------
    def players(self) -> list[Tank]:
        return [t for t in (self.p1, self.p2) if t is not None]

    def all_tanks(self) -> list[Tank]:
        return [t for t in (self.p1, self.p2) if t is not None] + self.enemies

    def tile(self, c: int, r: int):
        if 0 <= c < COLS and 0 <= r < ROWS:
            return self.grid[r][c]
        return None

    def _cells_of(self, rect: QRectF):
        c0 = int(math.floor(rect.left() / CELL))
        c1 = int(math.floor((rect.right() - 0.01) / CELL))
        r0 = int(math.floor(rect.top() / CELL))
        r1 = int(math.floor((rect.bottom() - 0.01) / CELL))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                yield c, r

    def can_move(self, tank: Tank, nx: float, ny: float) -> bool:
        h = TANK_SIZE / 2
        rect = QRectF(nx - h, ny - h, TANK_SIZE, TANK_SIZE)
        if rect.left() < 0 or rect.top() < 0 \
                or rect.right() > WORLD_W or rect.bottom() > WORLD_H:
            return False
        for c, r in self._cells_of(rect):
            t = self.tile(c, r)
            if t is not None and t.kind in TANK_BLOCK:
                return False
        for other in self.all_tanks():
            if other is tank or not other.alive:
                continue
            if rect.intersects(other.rect()):
                return False
        return True

    # ------------------------------------------------------------------
    # 主循环
    # ------------------------------------------------------------------
    def update(self, dt: float, inputs: dict) -> None:
        if self.over:
            self._update_effects(dt)
            return
        dt = min(dt, 0.05)
        self.elapsed += dt
        self.shake = max(0.0, self.shake - dt * 3.0)

        self._update_player(self.p1, inputs.get("p1"), dt)
        if self.p2 is not None:
            self._update_player(self.p2, inputs.get("p2"), dt)

        if self.mode == "campaign":
            self._update_campaign(dt)
        else:
            self._check_pvp_end()

        self._update_bullets(dt)
        self._update_powerups(dt)
        self._update_effects(dt)

    # ------------------------------------------------------------------
    # 玩家
    # ------------------------------------------------------------------
    def _update_player(self, tank: Tank, inp: dict | None, dt: float) -> None:
        tank.fire_cd = max(0.0, tank.fire_cd - dt)
        tank.invuln = max(0.0, tank.invuln - dt)
        tank.spawn_fx = max(0.0, tank.spawn_fx - dt)
        tank.moving = False
        if not tank.alive:
            tank.respawn_timer -= dt
            if tank.respawn_timer <= 0:
                self._try_respawn(tank)
            return
        if not inp:
            return
        direction = inp.get("dir")
        if direction is not None:
            tank.dir = direction
            self._move_tank(tank, dt)
        if inp.get("fire"):
            self._fire(tank)

    def _try_respawn(self, tank: Tank) -> None:
        if self.mode == "campaign" and self.lives <= 0:
            return
        cell = PVP_SPAWN_1 if tank.team == "p1" else PVP_SPAWN_2
        if self.mode == "campaign":
            cell = CAMPAIGN_SPAWN
        x, y = cell_center(cell)
        if not self.can_move(tank, x, y):
            tank.respawn_timer = 0.3
            return
        tank.reset_to(x, y, PLAYER_HP)

    def _move_tank(self, tank: Tank, dt: float) -> bool:
        dx, dy = DIR_VEC[tank.dir]
        nx = tank.x + dx * tank.speed * dt
        ny = tank.y + dy * tank.speed * dt
        if self.can_move(tank, nx, ny):
            tank.x, tank.y = nx, ny
            tank.moving = True
            tank.tread += dt
            return True
        return False

    def _fire(self, tank: Tank) -> None:
        if tank.fire_cd > 0 or not tank.alive:
            return
        tank.fire_cd = tank.fire_interval
        mx, my = tank.muzzle()
        self.bullets.append(Bullet(mx, my, tank.dir, tank))
        # 枪口火焰
        self.particles.extend(make_spark(mx, my, tank.dir))

    # ------------------------------------------------------------------
    # 单人闯关
    # ------------------------------------------------------------------
    def _update_campaign(self, dt: float) -> None:
        self.spawn_timer -= dt
        alive_enemies = [e for e in self.enemies if e.alive]
        if (self.spawned < self.enemy_total and len(alive_enemies) < CAMPAIGN_MAX_ALIVE
                and self.spawn_timer <= 0 and self.p1.alive):
            self._spawn_enemy()
            self.spawn_timer = max(1.1, 2.4 - self.spawned * 0.06) * self.rng.uniform(0.8, 1.2)
        for enemy in self.enemies:
            if enemy.alive:
                self._update_enemy(enemy, dt)
        if self.enemy_killed >= self.enemy_total and not any(e.alive for e in self.enemies):
            self.over = True
            self.result = "victory"

    def _spawn_enemy(self) -> None:
        px, py = self.p1.x, self.p1.y
        best = None
        for _ in range(220):
            c = self.rng.randint(COLS // 2 - 2, COLS - 2)
            r = self.rng.randint(1, ROWS - 2)
            t = self.tile(c, r)
            if t is None or t.kind != 0:
                continue
            x, y = cell_center((c, r))
            if math.hypot(x - px, y - py) < 300:
                continue
            if not self.can_move(self.p1, x, y):
                continue
            best = (x, y)
            break
        if best is None:
            return
        enemy = Tank("enemy", best[0], best[1], is_player=False)
        idx = self.spawned
        enemy.speed_bonus = min(0.35, idx * 0.018)
        enemy.invuln = 0.9
        enemy.spawn_fx = 0.6
        enemy.ai_dir_timer = 0.6
        self.enemies.append(enemy)
        self.spawned += 1
        self.particles.extend(make_explosion(best[0], best[1], 0.5, "#8ef2a0"))

    def _update_enemy(self, enemy: Tank, dt: float) -> None:
        enemy.fire_cd = max(0.0, enemy.fire_cd - dt)
        enemy.invuln = max(0.0, enemy.invuln - dt)
        enemy.spawn_fx = max(0.0, enemy.spawn_fx - dt)
        enemy.moving = False
        target = self.p1 if self.p1.alive else None
        if target is None:
            return

        dx = target.x - enemy.x
        dy = target.y - enemy.y
        aligned_v = abs(dx) < 16
        aligned_h = abs(dy) < 16

        # 瞄准射击
        can_shoot = False
        if aligned_v and self._line_clear(enemy.x, enemy.y, enemy.x, target.y, vertical=True):
            enemy.dir = 2 if dy > 0 else 0
            can_shoot = True
        elif aligned_h and self._line_clear(enemy.x, enemy.y, target.x, enemy.y, vertical=False):
            enemy.dir = 1 if dx > 0 else 3
            can_shoot = True
        if can_shoot:
            if enemy.fire_cd <= 0:
                self._fire(enemy)
                enemy.fire_cd = enemy.fire_interval * self.rng.uniform(1.0, 1.7) - enemy.speed_bonus
        else:
            enemy.ai_dir_timer -= dt
            if enemy.ai_dir_timer <= 0:
                enemy.dir = self._choose_dir(enemy, dx, dy)
                enemy.ai_dir_timer = self.rng.uniform(0.4, 1.0)

        moved = self._move_tank(enemy, dt)
        if not moved:
            enemy.ai_dir_timer = 0.0
            if enemy.fire_cd <= 0 and self.rng.random() < 0.07:
                self._fire(enemy)
                enemy.fire_cd = 1.2

    def _choose_dir(self, enemy: Tank, dx: float, dy: float) -> int:
        order = []
        if abs(dx) > abs(dy):
            order.append(1 if dx > 0 else 3)
            order.append(2 if dy > 0 else 0)
        else:
            order.append(2 if dy > 0 else 0)
            order.append(1 if dx > 0 else 3)
        order.extend((0, 1, 2, 3))
        seen = []
        for d in order:
            if d not in seen:
                seen.append(d)
        # 带一点随机，避免所有敌人走同一条路
        if self.rng.random() < 0.25:
            self.rng.shuffle(seen)
        for d in seen:
            vx, vy = DIR_VEC[d]
            if self.can_move(enemy, enemy.x + vx * 5, enemy.y + vy * 5):
                return d
        return enemy.dir

    def _line_clear(self, x0, y0, x1, y1, vertical: bool) -> bool:
        if vertical:
            step = 10 if y1 > y0 else -10
            y = y0
            while (y - y1) * step < 0:
                y += step
                t = self.tile(int(x0 // CELL), int(y // CELL))
                if t is not None and t.kind in BULLET_BLOCK:
                    return False
        else:
            step = 10 if x1 > x0 else -10
            x = x0
            while (x - x1) * step < 0:
                x += step
                t = self.tile(int(x // CELL), int(y0 // CELL))
                if t is not None and t.kind in BULLET_BLOCK:
                    return False
        return True

    # ------------------------------------------------------------------
    # 子弹
    # ------------------------------------------------------------------
    def _update_bullets(self, dt: float) -> None:
        for b in self.bullets:
            if not b.alive:
                continue
            b.age += dt
            travel = b.speed * dt
            steps = max(1, int(math.ceil(travel / 6.0)))
            step = travel / steps
            dx, dy = DIR_VEC[b.dir]
            for _ in range(steps):
                b.x += dx * step
                b.y += dy * step
                if not (0 <= b.x <= WORLD_W and 0 <= b.y <= WORLD_H):
                    b.alive = False
                    break
                if self._bullet_hit_wall(b):
                    break
                if self._bullet_hit_tank(b):
                    break
        self.bullets = [b for b in self.bullets if b.alive]

    def _bullet_hit_wall(self, b: Bullet) -> bool:
        rect = b.rect()
        cells = list(self._cells_of(rect))
        # 优先检查弹头中心所在格
        cc, cr = int(b.x // CELL), int(b.y // CELL)
        cells.sort(key=lambda c_r: (c_r[0] != cc) + (c_r[1] != cr))
        hit = None
        for c, r in cells:
            t = self.tile(c, r)
            if t is not None and t.kind in BULLET_BLOCK:
                hit = (c, r, t)
                break
        if hit is None:
            return False
        c, r, t = hit
        b.alive = False
        px, py = b.x, b.y
        self.particles.extend(make_spark(px, py, b.dir))
        self.shake = max(self.shake, 0.12)
        if t.kind == STEEL:      # 钢墙：不可破坏
            return True
        t.hp -= b.power
        if t.hp <= 0:
            t.kind = 0
            t.hp = 0
            self.grid_version += 1
            self.particles.extend(make_explosion(px, py, 0.55, "#d9b382"))
        else:
            self.grid_version += 1
        return True

    def _bullet_hit_tank(self, b: Bullet) -> bool:
        rect = b.rect()
        for t in self.all_tanks():
            if not t.alive or t is b.owner or t.team == b.team:
                continue
            if t.invuln > 0:
                continue
            if rect.intersects(t.rect()):
                b.alive = False
                self.damage_tank(t, 1, b.team)
                return True
        return False

    def damage_tank(self, tank: Tank, amount: int, from_team: str) -> None:
        if not tank.alive:
            return
        tank.hp -= amount
        if tank.hp > 0:
            self.particles.extend(make_explosion(tank.x, tank.y, 0.25, "#ffd166"))
            return
        self._kill_tank(tank, from_team)

    def _kill_tank(self, tank: Tank, from_team: str) -> None:
        tank.alive = False
        tank.moving = False
        self.shake = max(self.shake, 0.5)
        self.particles.extend(make_explosion(tank.x, tank.y, 1.0,
                                             tank.color if tank.is_player else "#ffb86b"))
        if tank.is_player:
            if self.mode == "pvp":
                other = "p2" if tank.team == "p1" else "p1"
                self.kills[other] += 1
                tank.respawn_timer = 1.8
            else:
                self.lives -= 1
                tank.respawn_timer = 2.2
                if self.lives <= 0:
                    self.over = True
                    self.result = "defeat"
        else:
            self.enemy_killed += 1
            if self.rng.random() < 0.22:
                self._spawn_powerup_at((tank.x, tank.y))

    def _check_pvp_end(self) -> None:
        if self.kills["p1"] >= PVP_KILL_TARGET:
            self.over, self.result = True, "p1"
        elif self.kills["p2"] >= PVP_KILL_TARGET:
            self.over, self.result = True, "p2"
        elif self.elapsed >= PVP_TIME_LIMIT:
            self.over = True
            if self.kills["p1"] > self.kills["p2"]:
                self.result = "p1"
            elif self.kills["p2"] > self.kills["p1"]:
                self.result = "p2"
            else:
                self.result = "draw"

    # ------------------------------------------------------------------
    # 道具
    # ------------------------------------------------------------------
    def _update_powerups(self, dt: float) -> None:
        self.pu_timer -= dt
        if self.pu_timer <= 0 and len(self.powerups) < 3:
            self._spawn_powerup_at(None)
            self.pu_timer = self.rng.uniform(6.0, 10.0)
        alive = []
        for p in self.powerups:
            p.age += dt
            p.ttl -= dt
            if p.ttl <= 0:
                continue
            for t in self.players():
                if t.alive and p.rect().intersects(t.rect()):
                    self._apply_powerup(t, p.kind)
                    p.taken = True
                    self.particles.extend(make_explosion(p.x, p.y, 0.35, "#7fd1ff"))
                    break
            if not p.taken:
                alive.append(p)
        self.powerups = alive

    def _spawn_powerup_at(self, xy) -> None:
        if xy is None:
            for _ in range(160):
                c = self.rng.randint(1, COLS - 2)
                r = self.rng.randint(1, ROWS - 2)
                t = self.tile(c, r)
                if t is None or t.kind != 0:
                    continue
                x, y = cell_center((c, r))
                if any(math.hypot(x - tk.x, y - tk.y) < 70 for tk in self.all_tanks()):
                    continue
                kind = self.rng.choices(PowerUp.KINDS, (0.55, 0.25, 0.20))[0]
                self.powerups.append(PowerUp(x, y, kind))
                return
        else:
            kind = self.rng.choices(PowerUp.KINDS, (0.5, 0.3, 0.2))[0]
            self.powerups.append(PowerUp(xy[0], xy[1], kind))

    def _apply_powerup(self, tank: Tank, kind: str) -> None:
        if kind == "power":
            tank.power = min(MAX_POWER, tank.power + 1)
            self.hint = f"{tank.name} 子弹威力提升至 {tank.power} 级"
        elif kind == "rapid":
            tank.rapid = min(3, tank.rapid + 1)
            self.hint = f"{tank.name} 射速提升"
        else:
            tank.hp = min(5, tank.hp + 1)
            tank.max_hp = max(tank.max_hp, tank.hp)
            self.hint = f"{tank.name} 装甲强化 +1"

    # ------------------------------------------------------------------
    # 粒子
    # ------------------------------------------------------------------
    def _update_effects(self, dt: float) -> None:
        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vx *= (1 - 2.6 * dt)
            p.vy *= (1 - 2.6 * dt)
            alive.append(p)
        self.particles = alive

    # ------------------------------------------------------------------
    # 额外工具
    # ------------------------------------------------------------------
    def remaining_enemies(self) -> int:
        return max(0, self.enemy_total - self.enemy_killed)

    def time_left(self) -> int:
        return max(0, int(PVP_TIME_LIMIT - self.elapsed))
