"""The programs that the commands run, each assembled from the parts it needs."""

NO_TWIN = "no twin is running; start it with humanoid-twin run"


class Refused(Exception):
    """The program cannot run now. The message says why and what to do."""
