import pytest

from chi.exception import CHIValueError
from chi.hardware import get_devices


def test_device_profiles_and_type(mocker):
    def board(name, kind, *profiles):
        return dict(
            uuid=name,
            device_name=name,
            device_type=kind,
            supported_device_profiles=list(profiles),
            authorized_projects=["all"],
            owning_project="owner",
        )

    catalog = mocker.patch("chi.hardware.requests.get").return_value
    catalog.json.return_value = [
        board("both", "pi4", "sensor", "camera", "gps"),
        board("camera", "pi4", "camera"),
        board("sensor", "pi4", "sensor"),
        board("other", "pi5", "camera", "sensor"),
    ]
    mocker.patch("chi.hardware.blazar").return_value.device.list.return_value = []

    def find(profiles, **filters):
        devices = get_devices(
            device_profiles=profiles, filter_unauthorized=False, **filters
        )
        return [d.device_name for d in devices]

    assert find(["camera", "sensor"]) == ["both", "other"]
    assert find(["camera", "sensor"], device_type="pi4") == ["both"]
    assert find([], device_type="pi4") == ["both", "camera", "sensor"]
    with pytest.raises(CHIValueError):
        find("camera")
