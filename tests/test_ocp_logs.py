import pytest

from src.log_parser import ocp_extended

pytestmark = [pytest.mark.ocp, pytest.mark.requirement("OCP-001")]


def test_ocp_extended_health(device):
    def read():
        result = device.nvme(
            "get-log", "--log-id=0xc0", "--log-len=512", "--raw-binary", check=False
        )
        if result.returncode and result.nvme_status in (0x01, 0x109):
            pytest.skip("QEMU OCP disabled or not implemented")
        assert result.returncode == 0, result.stderr.decode(errors="replace")
        return ocp_extended(result.stdout)

    before = read()
    # QEMU maps the first two 128-bit fields to backend byte accounting.
    from src.validators import transfer_args

    args = transfer_args(0, 1, device.lba_size, int(device.ns["nsze"]))
    device.nvme("read", *args, "--data=/dev/null", namespace=True)
    after = read()
    assert after["physical_media_units_read"] >= (
        before["physical_media_units_read"] + device.lba_size
    )
    assert after["physical_media_units_written"] >= before["physical_media_units_written"]
