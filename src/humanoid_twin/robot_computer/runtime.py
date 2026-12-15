"""Robot software environments shared by interactive runs and the walk test."""

import subprocess
from dataclasses import dataclass

from humanoid_twin.paths import ROOT


@dataclass(frozen=True)
class Runtime:
    image: str
    middleware: str

    def prepare(self) -> None:
        """Build the selected image on demand."""
        subprocess.run(["bash", ROOT / "scripts/build-robot-image.sh", self.image], check=True)


UPSTREAM = Runtime("humanoid-twin-robot:humble", "rmw_cyclonedds_cpp")
RUNTIMES = {"upstream": UPSTREAM}
