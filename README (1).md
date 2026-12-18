# 3D Survival

A first-person 3D survival game written in Python with the [Ursina](https://www.ursinaengine.org/) engine. Survive 3 in-game days in a forest shared with intelligent computer-controlled creatures.

## Setup

Requires Python 3.12 (newer versions may not support the 3D engine yet).

```
pip install ursina==7.0.0
python main.py
```

## Controls

| Key | Action |
|---|---|
| W A S D | Move |
| Mouse | Look |
| Shift | Sprint (uses stamina, hunters can hear you) |
| Ctrl | Sneak |
| Left click | Attack with spear |
| E | Drink, pick berries, or gather wood |
| Q | Eat food |
| F | Build a campfire (costs 3 wood) |
| Esc | Pause |
| R | Restart |

## Goal

Stay alive until the end of day 3. Keep your hunger and thirst up, or your health will drain. Nights are dangerous: hunters see less far but move faster and hit harder.

## The creatures

**Hunters (red)**
- See within a view cone and cannot see through trees or rocks
- Hear you when you sprint
- Predict where you are heading
- Call nearby hunters when they spot you
- Search your last known position after losing you
- Retreat when badly hurt
- Avoid campfires

**Prey (tan)**
- Flee from you and from hunters
- Drop meat when killed

## Resources

- **Ponds** restore thirst
- **Berry bushes** give food and regrow after 40 seconds
- **Trees** give wood
- **Prey** gives 2 food, hunters give 1

## Project layout

```
main.py   # the entire game
```

## Ideas for improvement

- Sound effects and music
- Textured 3D models
- More enemy and animal types
- Crafting and a building system
- Save and load
