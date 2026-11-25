"""Built-in worlds and stable imports for the BoxingGym paid worlds."""
from pathlib import Path


boxinggym_worlds = Path(__file__).resolve().parent.parent / 'experiments/boxinggym/worlds'
if boxinggym_worlds.is_dir():
    __path__.append(str(boxinggym_worlds))
