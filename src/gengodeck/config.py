# TOML configuration shared by presentations, themes, figures and vocabulary.
from pathlib import Path
import tomllib


# Read configuration tables without silently accepting an unexpected file format.
def load_config(path):
    path = Path(path)
    if path.suffix.lower() != '.toml':
        raise ValueError(f'{path}: expected a TOML configuration file')
    return tomllib.loads(path.read_text(encoding='utf-8'))
