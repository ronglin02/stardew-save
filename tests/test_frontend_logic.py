"""Run the DOM-independent crop regressions when Node.js is available."""
from pathlib import Path
import shutil
import subprocess

import pytest


def test_crop_engine() -> None:
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node.js is required for frontend calculation tests')
    root = Path(__file__).parents[1]
    subprocess.run([node, '--test', 'tests/js/crops.test.mjs'], cwd=root, check=True, capture_output=True, text=True)
