"""Register CLI options before pytest discovers test directories."""


def pytest_addoption(parser):
    parser.addoption("--emulator", action="store_true", help="Enable approved Linux QEMU target")
    parser.addoption("--isolated", action="store_true", help="Enable reset suite in isolation")
    parser.addoption("--config", default="config/default.yaml")
    parser.addoption("--evidence", default="reports/latest")
