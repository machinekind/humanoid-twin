"""Robot software environments shared by interactive runs and the walk test."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Runtime:
    image: str
    middleware: str


UPSTREAM = Runtime("humanoid-twin-robot:humble", "rmw_cyclonedds_cpp")
