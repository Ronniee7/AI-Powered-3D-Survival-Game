# Contributing

Thanks for your interest in improving 3D Survival! Bug reports, ideas and pull requests are all welcome.

## Getting started

1. Fork the repository and clone your fork.
2. Install the dependency (Python 3.12 recommended):

   ```
   pip install -r requirements.txt
   ```

3. Run the game to make sure everything works:

   ```
   python main.py
   ```

## Reporting bugs

Open an issue and include:

- What you expected to happen and what actually happened
- Steps to reproduce the problem
- Your operating system and Python version
- Any error message from the terminal

## Suggesting features

Open an issue describing the idea and why it would make the game better. Some ideas the project would welcome:

- Sound effects and music
- Textured 3D models
- New enemy or animal types
- Crafting and building
- Save and load

## Making changes

1. Create a branch for your change:

   ```
   git checkout -b my-feature
   ```

2. Keep the change focused on one thing.
3. Play the game for a few minutes to check your change works and nothing else broke.
4. Commit with a short, clear message, for example `Add wolf enemy with night-only spawning`.
5. Push your branch and open a pull request describing what you changed and why.

## Code style

- Follow [PEP 8](https://peps.python.org/pep-0008/).
- Use clear names for functions and variables.
- Add a short comment where the reason for something is not obvious, especially in the creature AI.
- Put game settings such as speeds and timers in clearly named values rather than scattering numbers through the code.

## Adding to the creature AI

Creatures follow a simple state machine (`wander`, `chase`, `search`, `flee`). If you add a new behavior:

- Give it its own state name
- Make sure there is a way back to `wander` so creatures never get stuck
- Test it at both day and night, since hunters behave differently after dark

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
