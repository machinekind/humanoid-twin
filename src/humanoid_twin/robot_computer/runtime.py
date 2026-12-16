"""Robot software environments shared by interactive runs and the walk test."""

import subprocess
from dataclasses import dataclass

from humanoid_twin.paths import ROOT
from humanoid_twin.robot_computer import docker


@dataclass(frozen=True)
class Runtime:
    image: str
    middleware: str
    inference_revision: str | None = None

    @classmethod
    def inference(cls, revision: str, middleware: str) -> Runtime:
        return cls(f"humanoid-twin-robot:jazzy-{revision[:12]}", middleware, revision)

    def prepare(self) -> None:
        """Build the selected image on demand."""
        if self.inference_revision is None:
            subprocess.run(["bash", ROOT / "scripts/build-robot-image.sh", self.image], check=True)
            return
        revision = f"INFERENCE_REVISION={self.inference_revision}"
        subprocess.run(
            [*docker.command(), "build", "-t", self.image, "--build-arg", revision, ROOT / "docker"], check=True
        )


UPSTREAM = Runtime("humanoid-twin-robot:humble", "rmw_cyclonedds_cpp")
RUNTIMES = {
    "upstream": UPSTREAM,
    "dds": Runtime.inference("49c7872c9dbb61de4b54799569d3e91d5022f4a4", "rmw_cyclonedds_cpp"),
    "zenoh": Runtime.inference("beeffb757206b4afab7a9bb9d62bcbe96827e700", "rmw_zenoh_cpp"),
}
