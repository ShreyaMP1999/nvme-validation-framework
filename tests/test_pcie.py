import json
from pathlib import Path

import pytest

pytestmark = [pytest.mark.pcie, pytest.mark.requirement("PCI-001")]


def test_virtual_pcie_identity(device, request):
    pci = device.approve()
    fields = {name: (pci / name).read_text().strip() for name in ["vendor", "device", "class"]}
    assert fields["class"] == "0x010802"
    result = device.runner.run(["lspci", "-D", "-s", pci.name, "-nnvv"])
    assert "Non-Volatile memory controller" in result.stdout.decode()
    fields["lspci"] = result.stdout.decode()
    fields["bdf"] = pci.name
    (Path(request.config.getoption("--evidence")) / "pcie.json").write_text(
        json.dumps(fields, indent=2)
    )
