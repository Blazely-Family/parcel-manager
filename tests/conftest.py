"""Lets the tests import the pure nodes directly, without Home Assistant.

The integration folder goes on the path, so `nodes` imports as a package of
its own and its modules' relative imports still work.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components" / "parcel_manager"))
