import pytest

pytestmark = [pytest.mark.admin, pytest.mark.requirement("ADM-001")]


def test_identify_controller(device):
    c, _ = device.identify()
    assert c["sn"].strip() == device.config["serial"]
    assert int(c["nn"]) >= 1
    namespaces = device.nvme("list-ns", "-o", "json").json()
    assert [entry["nsid"] for entry in namespaces["nsid_list"]] == [1]
    for key in ["vid", "ssvid", "ver", "oncs", "oacs", "mdts"]:
        assert isinstance(c[key], int)
    assert int(c["ver"]) >= 0x10400


def test_identify_namespace(device):
    _, n = device.identify()
    assert 0 < int(n["ncap"]) <= int(n["nsze"])
    assert 0 <= int(n["nuse"]) <= int(n["ncap"])
    assert int(n["nsze"]) * device.lba_size == device.config["namespace_bytes"]


def test_get_features(device):
    result = device.nvme("get-feature", "--feature-id=7")
    assert "0x07" in result.stdout.decode() or "0x7" in result.stdout.decode()


def test_invalid_namespace_rejected(device):
    result = device.nvme("id-ns", "--namespace-id=4294967294", check=False)
    assert result.returncode != 0
    assert result.nvme_status == 0x0B


def test_controller_ready(device):
    r = device.nvme("show-regs", "-o", "json").json()
    assert int(r["csts"]) & 1
    assert int(r["cap"]) > 0
