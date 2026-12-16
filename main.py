"""3D Survival: stay alive for 3 days among intelligent creatures.
Install:  pip install ursina==7.0.0
Run:      python main.py
"""
import random
from math import atan2, degrees, sin, pi

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController

WORLD = 45          # half-width of the map
DAY_LENGTH = 120    # seconds per full day and night
DAYS_TO_WIN = 3

app = Ursina()
window.title = "3D Survival"
window.exit_button.visible = False


def rgb(r, g, b, a=255):
    return color.rgba32(r, g, b, a)


def random_spot(min_from_center=8):
    while True:
        p = Vec3(random.uniform(-WORLD + 3, WORLD - 3), 0,
                 random.uniform(-WORLD + 3, WORLD - 3))
        if p.length() > min_from_center:
            return p


# ---------------- World ----------------
ground = Entity(model="plane", scale=WORLD * 2, color=rgb(70, 130, 60),
                texture="white_cube", texture_scale=(45, 45), collider="box")
sky = Sky(color=rgb(135, 200, 235))
obstacles = Entity()
solids = []  # (position, radius), used by creatures to walk around things

for x, z, sx, sz in [(0, WORLD, WORLD * 2, 1), (0, -WORLD, WORLD * 2, 1),
                     (WORLD, 0, 1, WORLD * 2), (-WORLD, 0, 1, WORLD * 2)]:
    Entity(parent=obstacles, model="cube", position=(x, 2, z),
           scale=(sx, 4, sz), color=rgb(90, 80, 70), collider="box")

trees = []
for _ in range(60):
    p = random_spot()
    trunk = Entity(parent=obstacles, model="cube", position=p + Vec3(0, 1.5, 0),
                   scale=(.7, 3, .7), color=rgb(110, 75, 45), collider="box")
    Entity(model="sphere", position=p + Vec3(0, 3.8, 0), scale=2.8,
           color=rgb(30, random.randint(80, 115), 40))
    trees.append(trunk)
    solids.append((p, .8))

for _ in range(20):
    p = random_spot()
    size = random.uniform(1.2, 2.8)
    Entity(parent=obstacles, model="cube", position=p + Vec3(0, size / 3, 0),
           scale=size, rotation_y=random.randint(0, 90),
           color=rgb(120, 120, 125), collider="box")
    solids.append((p, size * .7))

ponds = []
for _ in range(4):
    p = random_spot(12)
    Entity(model="sphere", position=p, scale=(7, .12, 7), color=rgb(50, 120, 220))
    ponds.append(p)


class Bush(Entity):
    def __init__(self, pos):
        super().__init__(model="sphere", position=pos + Vec3(0, .5, 0),
                         scale=1.1, color=rgb(45, 140, 55))
        self.berries = [Entity(parent=self, model="sphere", scale=.18,
                               color=color.red, position=o)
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


bushes = [Bush(random_spot(5)) for _ in range(25)]


# ---------------- Intelligent characters ----------------
class Creature(Entity):
    def __init__(self, pos, body_color, size):
        super().__init__(position=pos)
        self.body = Entity(parent=self, model="cube", color=body_color,
                           scale=(.8 * size, .7 * size, 1.3 * size), y=.7 * size)
        self.head = Entity(parent=self, model="cube", color=body_color,
                           scale=.55 * size, position=(0, 1.15 * size, .75 * size))
        for x in (-.12, .12):
            Entity(parent=self, model="cube", color=color.black, scale=.09 * size,
                   position=(x * size, 1.25 * size, 1.04 * size))
        self.base_color = body_color
        self.state = "wander"
        self.target = random_spot(0)
        self.timer = 0
        self.hurt_time = 0

    def move_to(self, goal, speed, dt):
        step = Vec3(goal.x - self.x, 0, goal.z - self.z)
        if step.length() < .3:
            return True
        step = step.normalized()
        # Steer around obstacles before bumping into them
        for p, r in solids:
            away = Vec3(self.x - p.x, 0, self.z - p.z)
            if away.length() < r + 1.2:
                side = Vec3(-away.z, 0, away.x).normalized()
                if side.dot(step) < 0:
                    side = -side
                step = (step + away.normalized() * .8 + side * .8).normalized()
        self.position += step * speed * dt
        self.x = clamp(self.x, -WORLD + 1.5, WORLD - 1.5)
        self.z = clamp(self.z, -WORLD + 1.5, WORLD - 1.5)
        self.rotation_y = degrees(atan2(step.x, step.z))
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

    def __init__(self, pos):
        super().__init__(pos, rgb(150, 40, 40), 1.1)
        self.hp = 100
        self.cooldown = 0
        self.last_seen = None

    def can_see_player(self, dist):
        sight = 14 if is_night() else 22
        if dist > sight:
            return False
        to_player = Vec3(player.x - self.x, 0, player.z - self.z).normalized()
        if dist > 4 and self.forward.dot(to_player) < .35:  # outside view cone
            return False
        eye = self.position + Vec3(0, 1.4, 0)
        aim = player.position + Vec3(0, 1.4, 0) - eye
        return not raycast(eye, aim.normalized(), distance=aim.length(),
                           traverse_target=obstacles).hit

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
        if self.hp < 35:
            self.state = "flee"
        elif sees or hears:
            if self.state != "chase":
                for other in hunters:  # call the pack
                    if other is not self and distance_xz(self.position, other.position) < 18:
                        other.alert(player.position)
            self.state = "chase"
            self.last_seen = Vec3(player.x, 0, player.z)
        elif self.state == "chase":
            self.state = "search"
            self.timer = 8

        if self.state == "chase":
            # Predict where the player is heading
            lead = player.velocity_estimate * min(dist / 10, .8)
            self.move_to(player.position + lead, 4.6 * night, dt)
            if dist < 1.8 and self.cooldown <= 0:
                damage_player(12 * night)
                self.cooldown = 1.3
        elif self.state == "search":
            self.timer -= dt
            if self.move_to(self.last_seen, 3.5 * night, dt):
                self.last_seen += Vec3(random.uniform(-6, 6), 0, random.uniform(-6, 6))
            if self.timer <= 0:
                self.state = "wander"
        elif self.state == "flee":
            away = self.position - player.position
            away.y = 0
            self.move_to(self.position + away.normalized() * 5, 5, dt)
            self.hp += 3 * dt
            if self.hp >= 60:
                self.state = "wander"
        else:
            self.wander(2 * night, dt)


class Prey(Creature):
    """Runs away from the player and from hunters. Kill it for meat."""

    def __init__(self, pos):
        super().__init__(pos, rgb(200, 165, 110), .75)
        self.hp = 40

    def think(self, dt):
        self.flash(dt)
        threats = [player] + hunters
        near = min(threats, key=lambda t: distance_xz(self.position, t.position))
        limit = 4 if near is player and held_keys["control"] else 9
        if distance_xz(self.position, near.position) < limit:
            away = self.position - near.position
            away.y = 0
            self.move_to(self.position + away.normalized() * 5, 6.2, dt)
        else:
            self.wander(1.8, dt)


# ---------------- Player and HUD ----------------
player = FirstPersonController(speed=6, position=(0, 1, 0))
player.velocity_estimate = Vec3(0, 0, 0)
spear = Entity(parent=camera, model="cube", color=rgb(160, 120, 70),
               scale=(.05, .05, 1.3), position=(.4, -.3, .8))
night_overlay = Entity(parent=camera.ui, model="quad", scale=(3, 2),
                       color=rgb(5, 5, 35, 0), z=1)
hud = Text(position=(-.86, .47))
message = Text(origin=(0, 0), position=(0, -.3))
banner = Text(origin=(0, 0), scale=2, position=(0, .1))
Text(text="WASD move | SHIFT sprint | CTRL sneak | CLICK attack | E gather/drink"
          " | Q eat | F campfire (3 wood) | ESC pause | R restart",
     origin=(0, 0), position=(0, -.47), scale=.75)

hunters, prey, fires = [], [], []
stats = {}
clock = 0
state = "play"
sprinting = False
message_time = 0


def say(text):
    global message_time
    message.text = text
    message_time = 3


def is_night():
    return (clock % DAY_LENGTH) > DAY_LENGTH * .6


def damage_player(amount):
    stats["health"] -= amount
    say("A hunter bit you!")


def reset():
    global clock, state
    for e in hunters + prey + fires:
        destroy(e)
    hunters.clear()
    prey.clear()
    fires.clear()
    stats.update(health=100, hunger=100, thirst=100, stamina=100, food=1, wood=0)
    clock, state = 0, "play"
    player.position = Vec3(0, 1, 0)
    player.ignore = False
    mouse.locked = True
    banner.text = ""
    hunters.extend(Hunter(random_spot(25)) for _ in range(5))
    prey.extend(Prey(random_spot(10)) for _ in range(10))
    say("Survive for 3 days. Find food and water. Beware at night.")


def attack():
    spear.animate_position((.25, -.25, 1.4), duration=.1)
    spear.animate_position((.4, -.3, .8), duration=.15, delay=.12)
    look = Vec3(camera.forward.x, 0, camera.forward.z).normalized()
    for c in hunters + prey:
        offset = Vec3(c.x - player.x, 0, c.z - player.z)
        if offset.length() < 3.2 and offset.normalized().dot(look) > .75:
            c.hp -= 34
            c.hurt_time = .15
            if isinstance(c, Hunter):
                c.alert(player.position)
            if c.hp <= 0:
                stats["food"] += 2 if isinstance(c, Prey) else 1
                (prey if isinstance(c, Prey) else hunters).remove(c)
                destroy(c)
                say("You got meat!")
            break


def interact():
    for p in ponds:
        if distance_xz(player.position, p) < 4.5:
            stats["thirst"] = 100
            return say("You drink fresh water.")
    for b in bushes:
        if b.regrow <= 0 and distance_xz(player.position, b.position) < 2.5:
            b.pick()
            stats["food"] += 1
            return say("You picked berries.")
    if any(distance_xz(player.position, t.position) < 2.5 for t in trees):
        stats["wood"] += 1
        return say("You gathered wood.")
    say("Nothing to use here.")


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
    elif key == "q" and stats["food"] > 0:
        stats["food"] -= 1
        stats["hunger"] = min(100, stats["hunger"] + 30)
        stats["health"] = min(100, stats["health"] + 8)
        say("You ate some food.")
    elif key == "f":
        if stats["wood"] < 3:
            return say("You need 3 wood.")
        stats["wood"] -= 3
        look = Vec3(player.forward.x, 0, player.forward.z).normalized()
        fire = Entity(model="diamond", color=color.orange, scale=(.8, 1.4, .8),
                      position=Vec3(player.x, .6, player.z) + look * 2)
        fire.life = 45
        fires.append(fire)
        say("Campfire lit. Hunters fear it.")


def update():
    global clock, state, sprinting, message_time
    if state != "play":
        return
    dt = min(time.dt, .05)
    clock += dt

    moving = any(held_keys[k] for k in "wasd")
    sprinting = bool(held_keys["shift"] and moving and stats["stamina"] > 1)
    player.speed = 9 if sprinting else 3 if held_keys["control"] else 6
    stats["stamina"] = clamp(stats["stamina"] + (-22 if sprinting else 12) * dt, 0, 100)
    move = (player.forward * (held_keys["w"] - held_keys["s"])
            + player.right * (held_keys["d"] - held_keys["a"]))
    player.velocity_estimate = move.normalized() * player.speed if moving else Vec3(0, 0, 0)

    stats["hunger"] = max(0, stats["hunger"] - .65 * dt)
    stats["thirst"] = max(0, stats["thirst"] - .9 * dt)
    if stats["hunger"] == 0 or stats["thirst"] == 0:
        stats["health"] -= 3 * dt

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

    # Keep the world populated
    if len(prey) < 6:
        prey.append(Prey(random_spot(30)))
    if len(hunters) < 4 + int(clock // DAY_LENGTH):
        spot = random_spot(30)
        if distance_xz(spot, player.position) > 25:
            hunters.append(Hunter(spot))

    # Smooth day and night
    light = clamp(sin((clock % DAY_LENGTH) / DAY_LENGTH * 2 * pi - .3) * 2 + .7, 0, 1)
    night_overlay.color = rgb(5, 5, 35, int((1 - light) * 165))

    day = int(clock // DAY_LENGTH) + 1
    hud.text = (f"Day {min(day, DAYS_TO_WIN)}  {'NIGHT' if is_night() else 'DAY'}\n"
                f"Health  {max(0, int(stats['health']))}\n"
                f"Hunger  {int(stats['hunger'])}\n"
                f"Thirst  {int(stats['thirst'])}\n"
                f"Stamina {int(stats['stamina'])}\n"
                f"Food {stats['food']}   Wood {stats['wood']}\n"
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
