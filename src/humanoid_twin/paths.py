"""Where the twin finds what it fetches and keeps what its processes share.

Pixi runs every task in the project root, so the paths start there.
"""

import os
from pathlib import Path

ROOT = Path(os.environ.get("PIXI_PROJECT_ROOT", Path.cwd()))
CACHE = ROOT / ".cache"
ROBOTO_ORIGIN = CACHE / "roboto_origin"
RPO_XML = ROBOTO_ORIGIN / "modules/rpo_description/mjcf/rpo.xml"
ROBOT_YAML = ROBOTO_ORIGIN / "modules/roboparty_deploy/src/inference/robots/rpo/robot.yaml"
