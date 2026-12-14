import sys
from pathlib import Path

# Each tool is a standalone folder, so put it on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
