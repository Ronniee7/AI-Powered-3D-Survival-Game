"""3D Survival v2: survive 3 days among wolves, bears and deer.
Install:  pip install ursina==7.0.0
Run:      python main.py
"""
import random
from math import atan2, cos, degrees, hypot, pi, sin

from panda3d.core import ClockObject
from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController

WORLD = 45          # half-width of the map
DAY_LENGTH = 120    # seconds per full day and night
DAYS_TO_WIN = 3

app = Ursina()
window.title = "3D Survival"
window.exit_button.visible = False
ClockObject.get_global_clock().set_max_dt(.05)


def rgb(r, g, b, a=255):
    return color.rgba32(*[int(clamp(v, 0, 255)) for v in (r, g, b)], a)


ponds = []  # (x, z, floor height)


def random_spot(min_from_center=8):
    while True:
        p = Vec3(random.uniform(-WORLD + 3, WORLD - 3), 0,
                 random.uniform(-WORLD + 3, WORLD - 3))
        if p.length() > min_from_center and all(hypot(p.x - c, p.z - d) > 11 for c, d, _ in ponds):
            return p


def base_h(x, z):
    flat = clamp((hypot(x, z) - 5) / 10, 0, 1)  # flat spawn area
    return (sin(x * .09) * cos(z * .08) * 3 + sin(x * .23 + z * .17) * .8 + sin(z * .31) * .4) * flat


for _ in range(4):
    s = random_spot(14)
    ponds.append((s.x, s.z, base_h(s.x, s.z) - .8))


def height(x, z):
    y = base_h(x, z)
    for cx, cz, floor in ponds:
        y += (floor - y) * clamp((10 - hypot(x - cx, z - cz)) / 5, 0, 1)
    return y


def on_ground(p):
    return Vec3(p.x, height(p.x, p.z), p.z)


# ---------------- World ----------------
def build_terrain():
    n = WORLD * 2
    verts, cols, tris = [], [], []
    for i in range(n + 1):
        for j in range(n + 1):
            x, z = i - WORLD, j - WORLD
            y = height(x, z)
            shade = clamp(1 - (height(x + 1, z) - height(x - 1, z)) * .12, .7, 1.15)
            rock = clamp((y - 2) / 2.5, 0, 1)
            sand = clamp((-.2 - y) * 2, 0, 1)
            r = (60 + 70 * rock + 120 * sand) * shade
            g = (125 + 5 * rock + 50 * sand) * shade
            b = (55 + 75 * rock + 30 * sand) * shade
            verts.append((x, y, z))
            cols.append(rgb(r, g, b))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            b, c = a + 1, a + n + 1
            d = c + 1
            # both windings so rendering and collision work from above
            tris += [(a, b, c), (b, d, c), (a, c, b), (b, c, d)]
    return Entity(model=Mesh(vertices=verts, triangles=tris, colors=cols), collider="mesh")


build_terrain()
sky = Sky(color=rgb(135, 200, 235))
obstacles = Entity()
solids = []   # (position, radius): creatures steer around these
trees, rocks = [], []

for x, z, sx, sz in [(0, WORLD, WORLD * 2, 1), (0, -WORLD, WORLD * 2, 1),
                     (WORLD, 0, 1, WORLD * 2), (-WORLD, 0, 1, WORLD * 2)]:
    Entity(parent=obstacles, model="cube", position=(x, 5, z), scale=(sx, 14, sz),
           color=rgb(90, 80, 70), collider="box")

for _ in range(70):
    p = on_ground(random_spot())
    trunk = Entity(parent=obstacles, model="cube", position=p + Vec3(0, 1.5, 0),
                   scale=(.7, 3, .7), color=rgb(110, 75, 45), collider="box")
    Entity(model="sphere", position=p + Vec3(0, 3.6, 0), scale=2.8, color=rgb(30, random.randint(80, 115), 40))
    Entity(model="sphere", position=p + Vec3(.4, 4.6, .2), scale=1.9, color=rgb(35, random.randint(95, 125), 45))
    trees.append(trunk)
    solids.append((p, .8))

for _ in range(22):
    p = on_ground(random_spot())
    size = random.uniform(1.2, 2.8)
    Entity(parent=obstacles, model="cube", position=p + Vec3(0, size / 3, 0), scale=size,
           rotation_y=random.randint(0, 90), color=rgb(120, 120, 125), collider="box")
    rocks.append(p)
    solids.append((p, size * .7))

for cx, cz, floor in ponds:
    Entity(model="sphere", position=(cx, floor + .35, cz), scale=(9, .1, 9), color=rgb(50, 120, 220))


class Bush(Entity):
    def __init__(self, pos):
        super().__init__(model="sphere", position=pos + Vec3(0, .5, 0), scale=1.1, color=rgb(45, 140, 55))
        self.berries = [Entity(parent=self, model="sphere", scale=.18, color=color.red, position=o)
                        for o in ((.45, .2, 0), (-.3, .3, .3), (0, .4, -.35))]
        self.regrow = 0

    def pick(self):
        self.regrow = 40
        for b in self.berries:
            b.enabled = False

    def tick(self, dt):
        if self.regrow > 0:
            self.regrow -= dt
            if self.regrow <= 0:
                for b in self.berries:
                    b.enabled = True


bushes = [Bush(on_ground(random_spot(5))) for _ in range(25)]


# ---------------- Intelligent characters ----------------
class Creature(Entity):
    def __init__(self, pos, body_color, size):
        super().__init__(position=pos)
        self.size = size
        self.body = Entity(parent=self, model="cube", color=body_color,
                           scale=(.8 * size, .7 * size, 1.3 * size), y=.75 * size)
        self.head = Entity(parent=self, model="cube", color=body_color,
                           scale=.55 * size, position=(0, 1.2 * size, .75 * size))
        self.legs = [Entity(parent=self, model="cube", color=body_color,
                            scale=(.18 * size, .5 * size, .18 * size),
                            position=(x * size, .25 * size, z * size))
                     for x in (-.3, .3) for z in (-.45, .45)]
        for x in (-.12, .12):
            Entity(parent=self, model="cube", color=color.black, scale=.09 * size,
                   position=(x * size, 1.3 * size, 1.04 * size))
        self.base_color = body_color
        self.walk = 0
        self.state = "wander"
        self.target = random_spot(0)
        self.timer = 0
        self.hurt_time = 0
        self.y = height(self.x, self.z)

    def move_to(self, goal, speed, dt):
        step = Vec3(goal.x - self.x, 0, goal.z - self.z)
        if step.length() < .3:
            return True
        step = step.normalized()
        for p, r in solids:  # steer around trees and rocks
            away = Vec3(self.x - p.x, 0, self.z - p.z)
            if away.length() < r + 1.2:
                side = Vec3(-away.z, 0, away.x).normalized()
                if side.dot(step) < 0:
                    side = -side
                step = (step + away.normalized() * .8 + side * .8).normalized()
        self.position += step * speed * dt
        self.x = clamp(self.x, -WORLD + 1.5, WORLD - 1.5)
        self.z = clamp(self.z, -WORLD + 1.5, WORLD - 1.5)
        self.y = height(self.x, self.z)
        self.rotation_y = degrees(atan2(step.x, step.z))
        self.walk += speed * dt * 1.6
        for k, leg in enumerate(self.legs):
            leg.rotation_x = sin(self.walk + (k % 2) * pi) * 30
        return False

    def wander(self, speed, dt):
        self.timer -= dt
        if self.move_to(self.target, speed, dt) or self.timer <= 0:
            self.target = random_spot(0)
            self.timer = random.uniform(4, 10)

    def flash(self, dt):
        self.hurt_time -= dt
        c = color.white if self.hurt_time > 0 else self.base_color
        self.body.color = self.head.color = c


class Hunter(Creature):
    """Sees, hears, remembers, calls the pack, retreats and fears fire."""
    HP, SPEED, DMG, SIZE, PACK, FLEE, KILL = 100, 4.6, 12, 1.0, True, 35, 1
    SIGHT = (22, 14)  # day, night
    COLOR = rgb(120, 120, 130)
    NAME = "wolf"

    def __init__(self, pos):
        super().__init__(pos, self.COLOR, self.SIZE)
        self.hp = self.HP
        self.cooldown = 0
        self.last_seen = None

    def can_see_player(self, dist):
        if dist > self.SIGHT[1 if is_night() else 0]:
            return False
        to_player = Vec3(player.x - self.x, 0, player.z - self.z).normalized()
        if dist > 4 and self.forward.dot(to_player) < .35:  # outside view cone
            return False
        eye = self.position + Vec3(0, 1.4, 0)
        aim = player.position + Vec3(0, 1.4, 0) - eye
        return not raycast(eye, aim.normalized(), distance=aim.length(), traverse_target=obstacles).hit

    def alert(self, spot):
        if self.state in ("wander", "search"):
            self.state = "search"
            self.last_seen = Vec3(spot.x, 0, spot.z)
            self.timer = 10

    def think(self, dt):
        self.flash(dt)
        self.cooldown -= dt
        dist = distance_xz(self.position, player.position)
        night = 1.25 if is_night() else 1.0
        sees = self.can_see_player(dist)
        hears = sprinting and dist < 16

        fire = next((f for f in fires if distance_xz(self.position, f.position) < 8), None)
        if fire:
            away = self.position - fire.position
            self.move_to(self.position + away.normalized() * 5, 4, dt)
            return
        if self.hp < self.FLEE:
            self.state = "flee"
        elif sees or hears:
            if self.state != "chase" and self.PACK:
                for other in hunters:
                    if other is not self and distance_xz(self.position, other.position) < 18:
                        other.alert(player.position)
            self.state = "chase"
            self.last_seen = Vec3(player.x, 0, player.z)
        elif self.state == "chase":
            self.state = "search"
            self.timer = 8

        if self.state == "chase":
            lead = player.velocity_estimate * min(dist / 10, .8)  # aim where the player is heading
            self.move_to(player.position + lead, self.SPEED * night, dt)
            if dist < 1.2 + self.SIZE * .7 and self.cooldown <= 0:
                damage_player(self.DMG * night, f"A {self.NAME} attacked you!")
                self.cooldown = 1.3
        elif self.state == "search":
            self.timer -= dt
            if self.move_to(self.last_seen, self.SPEED * .75 * night, dt):
                self.last_seen += Vec3(random.uniform(-6, 6), 0, random.uniform(-6, 6))
            if self.timer <= 0:
                self.state = "wander"
        elif self.state == "flee":
            away = self.position - player.position
            away.y = 0
            self.move_to(self.position + away.normalized() * 5, self.SPEED * 1.1, dt)
            self.hp += 3 * dt
            if self.hp >= self.HP * .6:
                self.state = "wander"
        else:
            self.wander(2 * night, dt)


class Wolf(Hunter):
    pass


class Bear(Hunter):
    HP, SPEED, DMG, SIZE, PACK, FLEE, KILL = 220, 3.9, 28, 1.9, False, 0, 3
    SIGHT = (14, 10)
    COLOR = rgb(100, 65, 40)
    NAME = "bear"


class Deer(Creature):
    """Runs from the player and from hunters. Kill it for meat."""

    def __init__(self, pos):
        super().__init__(pos, rgb(200, 165, 110), .75)
        self.hp = 40

    def think(self, dt):
        self.flash(dt)
        near = min([player] + hunters, key=lambda t: distance_xz(self.position, t.position))
        limit = 4 if near is player and held_keys["control"] else 9
        if distance_xz(self.position, near.position) < limit:
            away = self.position - near.position
            away.y = 0
            self.move_to(self.position + away.normalized() * 5, 6.2, dt)
        else:
            self.wander(1.8, dt)


# ---------------- Player and HUD ----------------
player = FirstPersonController(speed=6, position=(0, 2, 0))
player.velocity_estimate = Vec3(0, 0, 0)
spear = Entity(parent=camera, model="cube", color=rgb(160, 120, 70), scale=(.05, .05, 1.3), position=(.4, -.3, .8))
night_overlay = Entity(parent=camera.ui, model="quad", scale=(3, 2), color=rgb(5, 5, 35, 0), z=1)
hurt_overlay = Entity(parent=camera.ui, model="quad", scale=(3, 2), color=rgb(200, 0, 0, 0), z=.5)
hud = Text(position=(-.86, .47))
message = Text(origin=(0, 0), position=(0, -.3))
banner = Text(origin=(0, 0), scale=2, position=(0, .1))
Text(text="WASD move | SHIFT sprint | CTRL sneak | CLICK attack | E use | Q eat | F campfire (3 wood)"
          " | C stone spear (2 wood, 2 stone) | ESC pause | R restart",
     origin=(0, 0), position=(0, -.47), scale=.7)

hunters, prey, fires = [], [], []
stats = {}
clock = 0
state = "play"
sprinting = False
message_time = 0
hurt_alpha = 0
attack_cooldown = 0
warmup = 0


def say(text):
    global message_time
    message.text = text
    message_time = 3


def is_night():
    return (clock % DAY_LENGTH) > DAY_LENGTH * .6


def damage_player(amount, text):
    global hurt_alpha
    stats["health"] -= amount
    hurt_alpha = 130
    say(text)


def spawn_hunter(pos):
    bears = sum(isinstance(h, Bear) for h in hunters)
    hunters.append(Bear(pos) if bears < 2 and random.random() < .2 else Wolf(pos))


def reset():
    global clock, state, hurt_alpha, warmup
    for e in hunters + prey + fires:
        destroy(e)
    hunters.clear()
    prey.clear()
    fires.clear()
    stats.update(health=100, hunger=100, thirst=100, stamina=100, warmth=100,
                 wood=0, stone=0, berries=0, raw=0, cooked=0, dmg=34)
    spear.color = rgb(160, 120, 70)
    clock, state, hurt_alpha = 0, "play", 0
    player.position = Vec3(0, 2, 0)
    player.ignore = True
    warmup = 8
    mouse.locked = True
    banner.text = ""
    for _ in range(5):
        spawn_hunter(random_spot(25))
    prey.extend(Deer(random_spot(10)) for _ in range(10))
    say("Survive for 3 days. Find food and water. Nights are cold and deadly.")


def attack():
    global attack_cooldown
    if attack_cooldown > 0:
        return
    attack_cooldown = .45
    spear.animate_position((.25, -.25, 1.4), duration=.1)
    spear.animate_position((.4, -.3, .8), duration=.15, delay=.12)
    look = Vec3(camera.forward.x, 0, camera.forward.z).normalized()
    for c in hunters + prey:
        offset = Vec3(c.x - player.x, 0, c.z - player.z)
        if offset.length() < 3.2 + c.size * .3 and offset.normalized().dot(look) > .75:
            c.hp -= stats["dmg"]
            c.hurt_time = .15
            if isinstance(c, Hunter):
                c.alert(player.position)
            if c.hp <= 0:
                stats["raw"] += c.KILL if isinstance(c, Hunter) else 2
                (prey if isinstance(c, Deer) else hunters).remove(c)
                destroy(c)
                say("You got raw meat! Cook it at a campfire (E).")
            break


def interact():
    pos = player.position
    if stats["raw"] > 0 and any(distance_xz(pos, f.position) < 3.5 for f in fires):
        stats["cooked"] += stats["raw"]
        stats["raw"] = 0
        return say("You cooked all your meat.")
    if any(hypot(pos.x - cx, pos.z - cz) < 6 for cx, cz, _ in ponds):
        stats["thirst"] = 100
        return say("You drink fresh water.")
    for b in bushes:
        if b.regrow <= 0 and distance_xz(pos, b.position) < 2.5:
            b.pick()
            stats["berries"] += 2
            return say("You picked berries.")
    if any(distance_xz(pos, r) < 3.5 for r in rocks):
        stats["stone"] += 1
        return say("You collected stone.")
    if any(distance_xz(pos, t.position) < 2.5 for t in trees):
        stats["wood"] += 1
        return say("You gathered wood.")
    say("Nothing to use here.")


def eat():
    if stats["cooked"] > 0:
        stats["cooked"] -= 1
        stats["hunger"] = min(100, stats["hunger"] + 45)
        stats["health"] = min(100, stats["health"] + 12)
        say("Delicious cooked meat.")
    elif stats["berries"] > 0:
        stats["berries"] -= 1
        stats["hunger"] = min(100, stats["hunger"] + 15)
        say("You ate berries.")
    elif stats["raw"] > 0:
        stats["raw"] -= 1
        stats["hunger"] = min(100, stats["hunger"] + 25)
        damage_player(8, "Raw meat made you sick. Cook it first!")
    else:
        say("You have nothing to eat.")


def input(key):
    global state
    if key == "r":
        reset()
    elif key == "escape" and state in ("play", "pause"):
        state = "pause" if state == "play" else "play"
        player.ignore = state == "pause"
        mouse.locked = state == "play"
        banner.text = "PAUSED" if state == "pause" else ""
    elif state != "play":
        return
    elif key == "left mouse down":
        attack()
    elif key == "e":
        interact()
    elif key == "q":
        eat()
    elif key == "c":
        if stats["dmg"] > 34:
            say("You already have a stone spear.")
        elif stats["wood"] >= 2 and stats["stone"] >= 2:
            stats["wood"] -= 2
            stats["stone"] -= 2
            stats["dmg"] = 60
            spear.color = rgb(140, 140, 150)
            say("You crafted a stone spear! More damage.")
        else:
            say("You need 2 wood and 2 stone.")
    elif key == "f":
        if stats["wood"] < 3:
            return say("You need 3 wood.")
        stats["wood"] -= 3
        look = Vec3(player.forward.x, 0, player.forward.z).normalized()
        spot = on_ground(player.position + look * 2)
        fire = Entity(model="diamond", color=color.orange, scale=(.8, 1.4, .8), position=spot + Vec3(0, .6, 0))
        fire.life = 60
        fires.append(fire)
        say("Campfire lit. It keeps you warm and hunters away.")


def update():
    global clock, state, sprinting, message_time, hurt_alpha, attack_cooldown, warmup
    if state != "play":
        return
    if warmup > 0:
        warmup -= 1
        player.position = Vec3(0, 2, 0)
        player.ignore = warmup > 0
        return
    dt = min(time.dt, .05)
    clock += dt
    attack_cooldown -= dt

    moving = any(held_keys[k] for k in "wasd")
    sprinting = bool(held_keys["shift"] and moving and stats["stamina"] > 1)
    player.speed = 9 if sprinting else 3 if held_keys["control"] else 6
    stats["stamina"] = clamp(stats["stamina"] + (-22 if sprinting else 12) * dt, 0, 100)
    move = (player.forward * (held_keys["w"] - held_keys["s"])
            + player.right * (held_keys["d"] - held_keys["a"]))
    player.velocity_estimate = move.normalized() * player.speed if moving else Vec3(0, 0, 0)

    stats["hunger"] = max(0, stats["hunger"] - .65 * dt)
    stats["thirst"] = max(0, stats["thirst"] - .9 * dt)
    near_fire = any(distance_xz(player.position, f.position) < 7 for f in fires)
    if is_night() and not near_fire:
        stats["warmth"] = max(0, stats["warmth"] - 1.6 * dt)
    else:
        stats["warmth"] = min(100, stats["warmth"] + 8 * dt)
    if stats["hunger"] == 0 or stats["thirst"] == 0 or stats["warmth"] == 0:
        stats["health"] -= 2.5 * dt

    for c in hunters + prey:
        c.think(dt)
    for b in bushes:
        b.tick(dt)
    for f in fires[:]:
        f.life -= dt
        f.scale_y = 1.4 + sin(clock * 12) * .2
        if f.life <= 0:
            fires.remove(f)
            destroy(f)

    if len(prey) < 6:
        prey.append(Deer(random_spot(30)))
    if len(hunters) < 4 + int(clock // DAY_LENGTH):
        spot = random_spot(30)
        if distance_xz(spot, player.position) > 25:
            spawn_hunter(spot)

    light = clamp(sin((clock % DAY_LENGTH) / DAY_LENGTH * 2 * pi - .3) * 2 + .7, 0, 1)
    sky.color = rgb(10 + 125 * light, 15 + 185 * light, 40 + 195 * light)
    night_overlay.color = rgb(5, 5, 35, (1 - light) * 150)
    hurt_alpha = max(0, hurt_alpha - 220 * dt)
    hurt_overlay.color = rgb(200, 0, 0, hurt_alpha)

    day = int(clock // DAY_LENGTH) + 1
    hud.text = (f"Day {min(day, DAYS_TO_WIN)}  {'NIGHT' if is_night() else 'DAY'}\n"
                f"Health  {max(0, int(stats['health']))}\n"
                f"Hunger  {int(stats['hunger'])}\n"
                f"Thirst  {int(stats['thirst'])}\n"
                f"Warmth  {int(stats['warmth'])}\n"
                f"Stamina {int(stats['stamina'])}\n"
                f"Wood {stats['wood']}  Stone {stats['stone']}  Berries {stats['berries']}\n"
                f"Raw meat {stats['raw']}  Cooked {stats['cooked']}\n"
                f"Hunters chasing: {sum(h.state == 'chase' for h in hunters)}")

    message_time -= dt
    if message_time <= 0:
        message.text = ""

    if stats["health"] <= 0 or clock >= DAY_LENGTH * DAYS_TO_WIN:
        state = "over"
        player.ignore = True
        banner.text = ("YOU DIED" if stats["health"] <= 0 else "YOU SURVIVED!") + "\nPress R to restart"


reset()
app.run()
