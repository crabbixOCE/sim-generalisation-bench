"""Built-in worlds and archived experiments exposed under stable world IDs."""
from pathlib import Path


experiments = Path(__file__).resolve().parent.parent / 'experiments'
__path__.extend(str(directory) for directory in sorted(experiments.glob('*/worlds')))
