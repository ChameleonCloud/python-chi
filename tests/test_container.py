# Copyright 2021 University of Chicago
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from datetime import datetime
from io import BytesIO

import pytest
from zunclient.exceptions import Conflict, SessionError

from chi.container import Container, download, execute, upload


@pytest.fixture()
def now():
    return datetime(2021, 1, 1, 0, 0, 0, 0)


@pytest.fixture()
def device():
    container = Container(name="my-container", image_ref="image")
    container.id = "container_id"
    return container


def test_run_returns_the_zun_result_by_default(mocker, device):
    manager = mocker.patch("chi.container.zun")().containers

    result = device.run("pwd")

    assert result is manager.execute_run.return_value
    manager.execute_run.assert_called_once_with(
        device.id, "pwd", stdin=None, stdout=None, stderr=None, check=False
    )


def test_run_forwards_files_and_check(mocker, device):
    manager = mocker.patch("chi.container.zun")().containers
    source = BytesIO(b"sample")
    out = BytesIO()
    err = BytesIO()

    device.run(["cat"], stdin=source, stdout=out, stderr=err, check=True)

    manager.execute_run.assert_called_once_with(
        device.id, ["cat"], stdin=source, stdout=out, stderr=err, check=True
    )


def test_container_execute_returns_text(mocker, device):
    manager = mocker.patch("chi.container.zun")().containers
    result = manager.execute_run.return_value
    result.stdout = b"data\xff\n"
    result.stderr = b"cat: missing: No such file\n"
    result.returncode = 1

    output, status = device.execute("cat data missing")

    assert output == "data\ufffd\ncat: missing: No such file\n"
    assert status == "1"


def test_container_execute_requires_an_exit_code(mocker, device):
    manager = mocker.patch("chi.container.zun")().containers
    manager.execute_run.side_effect = SessionError(reason="connection lost")

    with pytest.raises(SessionError):
        device.execute("ls -l")


def test_container_upload_method(mocker):
    # Arrange
    mock_upload = mocker.patch("chi.container.upload")
    container = Container(
        name="test",
        image_ref="image",
        exposed_ports=[],
    )
    container.id = "fake_id"
    source = "/tmp/sourcefile"
    remote_dest = "/container/path"

    # Act
    container.upload(source, remote_dest)

    # Assert
    mock_upload.assert_called_once_with("fake_id", source, remote_dest)


def test_container_download_method(mocker):
    # Arrange
    mock_download = mocker.patch("chi.container.download")
    container = Container(
        name="test",
        image_ref="image",
        exposed_ports=[],
    )
    container.id = "fake_id"
    remote_source = "/container/path"
    dest = "/tmp/destfile"

    # Act
    container.download(remote_source, dest)

    # Assert
    mock_download.assert_called_once_with("fake_id", remote_source, dest)


def test_upload_uses_copy_to(mocker):
    client = mocker.patch("chi.container.zun")()

    result = upload("container_id", "./data", "/remote/path")

    assert result is None
    client.containers.copy_to.assert_called_once_with(
        "container_id", "./data", "/remote/path"
    )


def test_execute_uses_execute_run(mocker):
    zun_mock = mocker.patch("chi.container.zun")()
    result = zun_mock.containers.execute_run.return_value
    result.stdout = b"out\n"
    result.stderr = b"err\n"
    result.returncode = 3

    assert execute("container_id", "ls -l") == {"output": "out\nerr\n", "exit_code": 3}
    zun_mock.containers.execute_run.assert_called_once_with("container_id", "ls -l")


def test_download_uses_copy_from(mocker):
    zun_mock = mocker.patch("chi.container.zun")()

    download("container_id", "/root/data", "/tmp/dest")

    zun_mock.containers.copy_from.assert_called_once_with(
        "container_id", "/root/data", "/tmp/dest"
    )


def test_delete_calls_force(mocker):
    destroy_mock = mocker.patch("chi.container.destroy_container")
    container = Container(name="test", image_ref="img")
    container.id = "fake-id"

    container.delete()

    destroy_mock.assert_called_once_with("fake-id", force=True)
    assert container.id is None
    assert container._status is None


def test_submit_idempotent_returns_existing_without_create(mocker):
    # idempotent=true, wait=true
    chi_container = Container(name="dup-name", image_ref="img")
    existing_zun_container = mocker.Mock(uuid="existing-uuid", status="Running")

    mocker.patch("chi.container.get_container", return_value=existing_zun_container)
    create_mock = mocker.patch("chi.container.create_container")

    submit_result = chi_container.submit(
        idempotent=True, wait_for_active=True, wait_timeout=123, show="text"
    )
    create_mock.assert_not_called()
    existing_zun_container.wait.assert_called_once_with(status="Running", timeout=123)
    existing_zun_container.show.assert_called_once_with(
        type="text", wait_for_active=True
    )

    # submit returns only on idempotent=true
    assert submit_result is existing_zun_container


def test_submit_idempotent_returns_existing_without_create_no_wait(mocker):
    # idempotent=true, wait=false
    chi_container = Container(name="dup-name", image_ref="img")
    existing_zun_container = mocker.Mock(uuid="existing-uuid", status="Running")

    mocker.patch("chi.container.get_container", return_value=existing_zun_container)
    create_mock = mocker.patch("chi.container.create_container")

    submit_result = chi_container.submit(
        idempotent=True, wait_for_active=False, show=None
    )
    create_mock.assert_not_called()
    existing_zun_container.wait.assert_not_called()
    existing_zun_container.show.assert_not_called()

    # submit returns only on idempotent=true
    assert submit_result is existing_zun_container


def test_submit_duplicate_name_tracks_created_uuid(mocker):
    """Test the case where we re-run submit after a failure.

    An "old" container alreday already exists, with name = "dup-name".
    If idempotent=false, it should be possible to make a new container with the same name.
    However, name-based lookups will fail with a 409.
    """

    chi_container = Container(name="dup-name", image_ref="img")
    new_zun_container = mocker.Mock(uuid="new-uuid", status="Running")

    def _get_side_effect(ref):
        if ref == "dup-name":
            raise Conflict(
                "Multiple containers exist with same name. Please use the container uuid instead."
            )
        if ref == "new-uuid":
            return new_zun_container
        raise AssertionError(ref)

    mocker.patch("chi.container.create_container", return_value=new_zun_container)
    zun_mock = mocker.patch("chi.container.zun")()
    zun_mock.containers.get.side_effect = _get_side_effect

    # disable optional behavor from wait_for_active and show
    chi_container.submit(wait_for_active=False, show=None)
    assert chi_container.id == "new-uuid"


# --- Container.wait() status display tests ---


def _make_zun_state(mocker, status, detail=None, reason=None):
    return mocker.Mock(status=status, status_detail=detail, status_reason=reason)


def _setup_wait(mocker, states):
    """Common setup for wait tests: mock zun, ipynb check, and progress bar."""
    container = Container(name="t", image_ref="img")
    container.id = "fake"

    zun_mock = mocker.patch("chi.container.zun")()
    zun_mock.containers.get.side_effect = states
    mocker.patch("chi.container.context._is_ipynb", return_value=False)

    pb_cls = mocker.patch("chi.container.util.TimerProgressBar")
    pb = pb_cls.return_value

    def fake_wait(cb, expected, timeout, interval=5):
        for _ in states:
            if cb():
                return True
        return False

    pb.wait.side_effect = fake_wait
    return container, pb


def test_wait_logs_status_transitions(mocker):
    """Status changes produce log lines; same status does not."""
    states = [
        _make_zun_state(mocker, "Creating"),
        _make_zun_state(mocker, "Creating"),
        _make_zun_state(mocker, "Running"),
    ]
    container, pb = _setup_wait(mocker, states)

    container.wait(status="Running")

    log_calls = [c.args[0] for c in pb.log.call_args_list]
    assert any("Running" in log for log in log_calls)
    assert len(log_calls) == 1  # one transition


def test_wait_accumulates_events_without_duplicates(mocker):
    """Different details accumulate; same detail is not repeated."""
    states = [
        _make_zun_state(mocker, "Creating", detail="Pulling image"),
        _make_zun_state(mocker, "Creating", detail="Pulling image"),
        _make_zun_state(mocker, "Creating", detail="Configuring net"),
        _make_zun_state(mocker, "Running"),
    ]
    container, pb = _setup_wait(mocker, states)

    captured_updates = []
    pb.update_status.side_effect = lambda msg: captured_updates.append(msg)

    container.wait(status="Running")

    creating_updates = [u for u in captured_updates if "Creating" in u]
    last_creating = creating_updates[-1]
    assert "Pulling image" in last_creating
    assert "Configuring net" in last_creating
    assert last_creating.count("Pulling image") == 1


def test_wait_stops_on_error(mocker):
    """Error status stops the wait loop and is logged."""
    states = [
        _make_zun_state(mocker, "Creating"),
        _make_zun_state(mocker, "Error", detail="OOM", reason="Out of memory"),
    ]
    container, pb = _setup_wait(mocker, states)

    container.wait(status="Running")

    log_calls = [c.args[0] for c in pb.log.call_args_list]
    assert any("Error" in log for log in log_calls)
