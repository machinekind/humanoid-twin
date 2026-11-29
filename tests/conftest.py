import subprocess

import pytest

INTERFACE = "vcan_test"


@pytest.fixture
def vcan():
    """A vcan interface. Creating one needs CAP_NET_ADMIN, which the
    test-can and test-driver tasks get in a network namespace of their own."""
    try:
        subprocess.run(["ip", "link", "add", INTERFACE, "type", "vcan"], check=True, capture_output=True)
        subprocess.run(["ip", "link", "set", INTERFACE, "up"], check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("cannot create a vcan interface")
    yield INTERFACE
    subprocess.run(["ip", "link", "del", INTERFACE], check=False)
