import json
from datetime import datetime, timedelta, timezone

import pytest
from blazarclient.exception import BlazarClientException

from chi.exception import CHIValueError, ResourceError, ServiceError
from chi.lease import (
    Lease,
    MultiSiteLease,
    extend_leases,
    get_lease,
    get_multi_site_lease,
    leases_dataframe,
    list_leases,
    load_lease,
    show_leases,
)


@pytest.fixture()
def now():
    return datetime(2021, 1, 1, 0, 0, 0, 0)


def example_reserve_node():
    """Reserve a bare metal node.

    Multiple nodes can be reserved at once by changing the `count` variable.
    This example makes a reservation for the "compute_skylake" node type.
    [See here](https://chameleoncloud.readthedocs.io/en/latest/technical/reservations.html#chameleon-node-types)
    for a complete list of node types available currently.

    <div class="alert alert-info">

    **Functions used in this example:**

    * [add_node_reservation](../modules/lease.html#chi.lease.add_node_reservation)
    * [lease_duration](../modules/lease.html#chi.lease.lease_duration)
    * [create_lease](../modules/lease.html#chi.lease.create_lease)

    </div>

    """
    from chi.lease import add_node_reservation, create_lease, lease_duration

    lease_name = "myLease"
    node_type = "compute_skylake"
    start_date, end_date = lease_duration(days=1)

    # Build list of reservations (in this case there is only one reservation)
    reservations = []
    add_node_reservation(reservations, count=1, node_type=node_type)
    # Create the lease
    create_lease(lease_name, reservations, start_date=start_date, end_date=end_date)


def test_example_reserve_node(mocker, now):
    mocker.patch("chi.lease.utcnow", return_value=now)
    mocker.patch("chi.context.session")
    blazar = mocker.patch("chi.lease.blazar")()

    example_reserve_node()

    blazar.lease.create.assert_called_once_with(
        name="myLease",
        start="2021-01-01 00:01",
        end="2021-01-02 00:00",
        events=[],
        reservations=[
            {
                "resource_type": "physical:host",
                "hypervisor_properties": "",
                "max": 1,
                "min": 1,
                "resource_properties": '["==", "$node_type", "compute_skylake"]',
            }
        ],
    )


def example_reserve_network():
    """Reserve a VLAN segment.

    This example illustrates how to reserve an isolated VLAN in order to
    ensure your network experiment is not subject to cross-traffic from other
    experimenters.

    This is also how you reserve
    [stitchable VLANs](https://chameleoncloud.readthedocs.io/en/latest/technical/networks/networks_stitching.html)
    provided through ExoGENI. For these VLANs, you must set `physical_network`
    to "exogeni".

    <div class="alert alert-info">

    **Functions used in this example:**

    * [add_network_reservation](../modules/lease.html#chi.lease.add_network_reservation)
    * [lease_duration](../modules/lease.html#chi.lease.lease_duration)
    * [create_lease](../modules/lease.html#chi.lease.create_lease)

    </div>

    """
    from chi.lease import add_network_reservation, create_lease, lease_duration

    lease_name = "myLease"
    network_name = f"{lease_name}Network"
    of_controller_ip = None
    of_controller_port = None
    vswitch_name = None
    physical_network = "physnet1"
    start_date, end_date = lease_duration(days=1)

    # Build list of reservations (in this case there is only one reservation)
    reservations = []
    add_network_reservation(
        reservations,
        network_name=network_name,
        of_controller_ip=of_controller_ip,
        of_controller_port=of_controller_port,
        vswitch_name=vswitch_name,
        physical_network=physical_network,
    )

    # Create the lease
    create_lease(lease_name, reservations, start_date=start_date, end_date=end_date)


def example_reserve_floating_ip():
    """Reserve a floating IP.

    While it's possible to allocate a floating IP ad hoc from Chameleon most
    of the time, there are a limited amount of IPs and they are sometimes
    exhausted. You can reserve a floating IP to ensure you have access to one
    to attach to your experimental nodes to allow, e.g., external SSH
    connectivity.

    [See here](https://www.chameleoncloud.org/blog/2019/02/27/save-planet-use-fewer-ips/)
    for some tips on how to make the most out of a single floating IP, which
    can help you avoid excessive charges.

    <div class="alert alert-info">

    **Functions used in this example:**

    * [add_fip_reservation](../modules/lease.html#chi.lease.add_fip_reservation)
    * [lease_duration](../modules/lease.html#chi.lease.lease_duration)
    * [create_lease](../modules/lease.html#chi.lease.create_lease)

    </div>

    """
    from chi.lease import add_fip_reservation, create_lease, lease_duration

    lease_name = "myLease"
    start_date, end_date = lease_duration(days=1)

    # Build list of reservations (in this case there is only one reservation)
    reservation_list = []
    add_fip_reservation(reservation_list, count=1)

    # Create the lease
    create_lease(lease_name, reservation_list, start_date=start_date, end_date=end_date)


def test_example_reserve_floating_ip(mocker, now):
    mocker.patch("chi.lease.utcnow", return_value=now)
    mocker.patch("chi.context.session")
    blazar = mocker.patch("chi.lease.blazar")()
    mocker.patch("chi.lease.get_network_id", return_value="public-net-id")

    example_reserve_floating_ip()

    blazar.lease.create.assert_called_once_with(
        name="myLease",
        start="2021-01-01 00:01",
        end="2021-01-02 00:00",
        events=[],
        reservations=[
            {
                "resource_type": "virtual:floatingip",
                "amount": 1,
                "network_id": "public-net-id",
            }
        ],
    )


def example_reserve_multiple_resources():
    """Reserve multiple types of resources in a single lease.

    <div class="alert alert-info">

    **Functions used in this example:**

    * [add_node_reservation](../modules/lease.html#chi.lease.add_node_reservation)
    * [add_network_reservation](../modules/lease.html#chi.lease.add_network_reservation)
    * [add_fip_reservation](../modules/lease.html#chi.lease.add_fip_reservation)
    * [lease_duration](../modules/lease.html#chi.lease.lease_duration)
    * [create_lease](../modules/lease.html#chi.lease.create_lease)

    </div>

    """
    from chi.lease import (
        add_fip_reservation,
        add_network_reservation,
        add_node_reservation,
        create_lease,
        lease_duration,
    )

    lease_name = "myLease"
    start_date, end_date = lease_duration(days=1)

    # Build list of reservations
    reservations = []
    add_node_reservation(reservations, count=1, node_type="compute_skylake")
    add_network_reservation(reservations, network_name=f"{lease_name}Network")
    add_fip_reservation(reservations, count=1)

    # Create the lease
    create_lease(lease_name, reservations, start_date=start_date, end_date=end_date)


def _lease_json(*resource_types, **fields):
    return {
        "id": "lease-id",
        "name": "myLease",
        "created_at": "2021-01-01 00:00:00",
        "start_date": "2021-01-01T00:00:00.000000",
        "end_date": "2021-01-02T00:00:00.000000",
        "reservations": [
            {"id": f"res-{i}", "resource_type": t} for i, t in enumerate(resource_types)
        ],
        **fields,
    }


def _site_clients(mocker, *sites):
    """A mock Blazar client for each site, used through that site's session"""
    clients = {site: mocker.Mock() for site in sites}
    mocker.patch("chi.context.session", side_effect=lambda site=None: site)
    mocker.patch("chi.lease.blazar", side_effect=lambda session: clients[session])
    return clients


def test_list_leases_at_every_site(mocker, capsys):
    clients = _site_clients(mocker, "CHI@UC", "CHI@NU", "KVM")
    mocker.patch("chi.context.list_sites", return_value=dict.fromkeys(clients))
    for site, client in clients.items():
        client.lease.list.return_value = [_lease_json(id=f"{site} lease")]
    clients["CHI@NU"].lease.list.side_effect = Exception("Unauthorized")

    leases = list_leases(all_sites=True)

    assert [(lease.site, lease.id) for lease in leases] == [
        ("CHI@UC", "CHI@UC lease"),
        ("KVM", "KVM lease"),
    ]
    assert "Skipped CHI@NU, could not list its leases: Unauthorized" in (
        capsys.readouterr().out
    )


def test_lease_actions_go_to_its_site(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    uc = clients["CHI@UC"].lease
    uc.update.return_value = _lease_json(end_date="2021-01-03T00:00:00.000000")
    get = mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease(lease_json=_lease_json())
    get.return_value = "CHI@TACC"

    lease.extend(timedelta(days=1))
    assert lease.end_date == datetime(2021, 1, 3)
    lease.delete()

    uc.update.assert_called_once_with("lease-id", prolong_for="86400s")
    uc.delete.assert_called_once_with("lease-id")
    assert not clients["CHI@TACC"].mock_calls


def test_extend_unsubmitted_lease():
    lease = Lease("myLease", duration=timedelta(hours=1))
    with pytest.raises(ResourceError):
        lease.extend(timedelta(days=1))


def test_submit_goes_to_site_in_use(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@TACC"].lease.create.return_value = _lease_json("physical:host")
    get = mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease("myLease", duration=timedelta(hours=1))
    get.return_value = "CHI@TACC"
    lease.add_node_reservation(amount=1, node_type="compute_skylake")

    lease.submit(wait_for_active=False)

    clients["CHI@TACC"].lease.create.assert_called_once()
    clients["CHI@UC"].lease.create.assert_not_called()
    assert lease.site == "CHI@TACC"


def test_get_lease_at_site(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@TACC"].lease.get.return_value = _lease_json(status="ACTIVE")
    mocker.patch("chi.context.get", return_value="CHI@UC")

    lease = get_lease("lease-id", site="CHI@TACC")

    assert (lease.site, lease.id) == ("CHI@TACC", "lease-id")
    clients["CHI@TACC"].lease.get.assert_called_once_with("lease-id")


def test_submit_idempotent_keeps_existing_lease(mocker):
    clients = _site_clients(mocker, "CHI@UC")
    clients["CHI@UC"].lease.get.return_value = _lease_json(
        id="existing", status="PENDING"
    )
    mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease("myLease", duration=timedelta(hours=1))

    lease.submit(wait_for_active=False, idempotent=True)

    assert lease.id == "existing"
    clients["CHI@UC"].lease.create.assert_not_called()


def _leases_named(client, *lease_jsons):
    """Blazar leases that can only be found by ID, or by listing them"""
    by_id = {lease["id"]: lease for lease in lease_jsons}

    def get(ref):
        if ref not in by_id:
            raise BlazarClientException(code=404)
        return by_id[ref]

    client.lease.get.side_effect = get
    client.lease.list.return_value = list(lease_jsons)


def test_submit_idempotent_ignores_ended_lease_with_same_name(mocker):
    clients = _site_clients(mocker, "CHI@UC")
    _leases_named(
        clients["CHI@UC"],
        _lease_json(id="ended", status="TERMINATED"),
        _lease_json(id="live", status="PENDING", created_at="2020-12-31 00:00:00"),
    )
    mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease("myLease", duration=timedelta(hours=1))

    lease.submit(wait_for_active=False, idempotent=True)

    assert lease.id == "live"
    clients["CHI@UC"].lease.create.assert_not_called()
    clients["CHI@UC"].lease.list.assert_called_with(lease_name="myLease")


def test_submit_idempotent_after_leases_with_same_name_ended(mocker):
    clients = _site_clients(mocker, "CHI@UC")
    _leases_named(
        clients["CHI@UC"],
        _lease_json(id="first", status="TERMINATED"),
        _lease_json(id="second", status="TERMINATED", created_at="2021-01-02 00:00:00"),
    )
    clients["CHI@UC"].lease.create.return_value = _lease_json(id="new")
    mocker.patch("chi.context.get", return_value="CHI@UC")

    assert get_lease("myLease", site="CHI@UC").id == "second"
    lease = Lease("myLease", duration=timedelta(hours=1))
    lease.add_node_reservation(amount=1, node_type="compute_skylake")
    lease.submit(wait_for_active=False, idempotent=True)

    assert lease.id == "new"


def test_get_lease_with_two_live_leases_of_same_name(mocker):
    clients = _site_clients(mocker, "CHI@UC")
    _leases_named(
        clients["CHI@UC"],
        _lease_json(id="a", status="ACTIVE"),
        _lease_json(id="b", status="PENDING"),
    )

    with pytest.raises(ResourceError, match="Multiple leases found"):
        get_lease("myLease", site="CHI@UC")


def test_reserved_floating_ips_come_from_lease_site(mocker):
    mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease(lease_json=_lease_json("virtual:floatingip"))
    mocker.patch("chi.context.session", side_effect=lambda site=None: site)
    neutron = mocker.patch("chi.network.neutron")
    neutron.return_value.list_floatingips.return_value = {
        "floatingips": [
            {"floating_ip_address": "192.5.87.1", "tags": ["reservation:res-0"]},
            {"floating_ip_address": "192.5.87.2", "tags": []},
        ]
    }

    assert lease.get_reserved_floating_ips() == ["192.5.87.1"]
    neutron.assert_called_once_with(session="CHI@UC")


def test_leases_dataframe(mocker, monkeypatch):
    monkeypatch.setenv("OS_USERNAME", "me@example.com")
    mine = Lease(
        lease_json=_lease_json(
            "physical:host", "physical:host", "network", id="mine", status="ACTIVE"
        )
    )
    theirs = Lease(lease_json=_lease_json("device", id="theirs", status="PENDING"))
    mine.user_id, theirs.user_id = "me", "them"
    mine.site, theirs.site = "CHI@UC", "CHI@Edge"
    mocker.patch("chi.lease.list_leases", return_value=[mine, theirs])
    mocker.patch("chi.context.session").return_value.get_user_id.return_value = "me"
    mocker.patch("chi.lease.get_project_name", return_value="CHI-123")

    df = leases_dataframe(all_sites=True)

    columns = ["Site", "Status", "User", "Project", "End", "# Nodes", "# Devices"]
    assert df[columns + ["# Networks", "Lease ID", "Mine"]].values.tolist() == [
        ["CHI@UC", "ACTIVE", "me@example.com", "CHI-123", datetime(2021, 1, 2)]
        + [2, 0, 1, "mine", True],
        ["CHI@Edge", "PENDING", "them", "CHI-123", datetime(2021, 1, 2)]
        + [0, 1, 0, "theirs", False],
    ]


def test_show_leases_without_leases(mocker, capsys):
    mocker.patch("chi.lease.list_leases", return_value=[])
    display = mocker.patch("chi.lease.display")

    show_leases()

    assert "No leases found" in capsys.readouterr().out
    display.assert_not_called()


def test_show_leases_remaining_time_in_utc(mocker):
    now = datetime(2021, 1, 1, 12, tzinfo=timezone.utc)
    mocker.patch("chi.lease.utcnow", return_value=now)
    lease = Lease(lease_json=_lease_json(status="ACTIVE"))
    mocker.patch("chi.lease.list_leases", return_value=[lease])
    mocker.patch("chi.context.session")
    mocker.patch("chi.lease.get_project_name", return_value="CHI-123")
    display = mocker.patch("chi.lease.display")

    show_leases()

    assert display.call_args.args[0].data["Remaining"].tolist() == ["00d 12h"]


def test_lease_display_refreshes_once_with_remaining_time_in_utc(mocker):
    now = datetime(2021, 1, 1, 12, tzinfo=timezone.utc)
    mocker.patch("chi.lease.utcnow", return_value=now)
    display = mocker.patch("chi.lease.display")
    clients = _site_clients(mocker, "CHI@UC")
    clients["CHI@UC"].lease.get.return_value = _lease_json(status="ACTIVE")
    lease = Lease(lease_json=_lease_json(status="PENDING"))
    lease.site = "CHI@UC"

    lease._ipython_display_()

    clients["CHI@UC"].lease.get.assert_called_once_with("lease-id")
    html = [child.value for child in display.call_args.args[0].children]
    assert "<b>Status:</b> ACTIVE" in html
    assert "<b>Remaining:</b> 00d 12h 00m" in html


def test_extend_leases_ending_soon(mocker, capsys):
    mocker.patch("chi.lease.utcnow", return_value=datetime(2021, 1, 1, 12))
    mocker.patch("chi.context.session").return_value.get_user_id.return_value = "me"
    later = "2021-01-05T00:00:00.000000"
    lease_jsons = {
        lease["id"]: lease
        for lease in [
            _lease_json(id="ending", user_id="me", status="ACTIVE"),
            _lease_json(id="refused", user_id="me", status="ACTIVE"),
            _lease_json(id="later", user_id="me", status="ACTIVE", end_date=later),
            _lease_json(id="pending", user_id="me", status="PENDING"),
            _lease_json(id="labmates", user_id="them", status="ACTIVE"),
        ]
    }

    def update(lease_id, prolong_for):
        if lease_id == "refused":
            raise BlazarClientException("Lease is already as long as allowed")
        return {**lease_jsons[lease_id], "end_date": "2021-01-03T00:00:00.000000"}

    blazar = mocker.patch("chi.lease.blazar").return_value
    blazar.lease.list.return_value = list(lease_jsons.values())
    blazar.lease.update.side_effect = update

    extended = extend_leases(timedelta(days=1))

    assert [(lease.id, lease.end_date) for lease in extended] == [
        ("ending", datetime(2021, 1, 3))
    ]
    assert "Lease is already as long as allowed" in capsys.readouterr().out


def _multi_site_lease(mocker, sites):
    get = mocker.patch("chi.context.get")
    leases = MultiSiteLease("myLease", end_date=datetime(2021, 1, 2))
    for site in sites:
        get.return_value = site
        leases.add_lease().add_node_reservation(amount=1, node_type="compute_skylake")
    return leases


def test_multi_site_lease_submits_at_every_site(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    for site, client in clients.items():
        client.lease.create.return_value = _lease_json(id=f"{site} lease")
    leases = _multi_site_lease(mocker, clients)

    leases.submit(wait_for_active=False)

    assert [(lease.site, lease.id) for lease in leases.leases] == [
        ("CHI@UC", "CHI@UC lease"),
        ("CHI@TACC", "CHI@TACC lease"),
    ]
    for client in clients.values():
        assert client.lease.create.call_args.kwargs["start"] == "now"
        assert client.lease.create.call_args.kwargs["end"] == "2021-01-02 00:00"


def test_multi_site_lease_deletes_leases_when_a_site_fails(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.create.return_value = _lease_json()
    clients["CHI@TACC"].lease.create.side_effect = BlazarClientException(
        "Not enough hosts available"
    )
    leases = _multi_site_lease(mocker, clients)

    with pytest.raises(ResourceError):
        leases.submit(wait_for_active=False)

    clients["CHI@UC"].lease.delete.assert_called_once_with("lease-id")


def test_multi_site_lease_idempotent_keeps_existing_leases(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.get.return_value = _lease_json(
        id="existing", status="PENDING"
    )
    clients["CHI@TACC"].lease.get.side_effect = BlazarClientException(code=404)
    clients["CHI@TACC"].lease.list.return_value = []
    clients["CHI@TACC"].lease.create.side_effect = BlazarClientException(
        "Not enough hosts available"
    )
    leases = _multi_site_lease(mocker, clients)

    with pytest.raises(ResourceError):
        leases.submit(wait_for_active=False, idempotent=True)

    assert leases.leases[0].id == "existing"
    clients["CHI@UC"].lease.create.assert_not_called()
    clients["CHI@UC"].lease.delete.assert_not_called()
    clients["CHI@TACC"].lease.create.assert_called_once()


def test_multi_site_lease_waits_for_every_site(mocker):
    mocker.patch("chi.util.time.sleep")
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    for client in clients.values():
        client.lease.create.return_value = _lease_json(status="PENDING")
    clients["CHI@UC"].lease.get.return_value = _lease_json(status="ACTIVE")
    clients["CHI@TACC"].lease.get.side_effect = [
        _lease_json(status="PENDING"),
        _lease_json(status="ACTIVE"),
    ]
    leases = _multi_site_lease(mocker, clients)

    leases.submit()

    assert [lease._status for lease in leases.leases] == ["ACTIVE", "ACTIVE"]
    assert clients["CHI@TACC"].lease.get.call_count == 2


def test_multi_site_lease_deletes_leases_when_a_site_errors(mocker):
    mocker.patch("chi.util.time.sleep")
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    for client in clients.values():
        client.lease.create.return_value = _lease_json(status="PENDING")
    clients["CHI@UC"].lease.get.return_value = _lease_json(status="PENDING")
    clients["CHI@TACC"].lease.get.return_value = _lease_json(status="ERROR")
    leases = _multi_site_lease(mocker, clients)

    with pytest.raises(ResourceError, match="CHI@TACC is ERROR"):
        leases.submit()

    for client in clients.values():
        client.lease.delete.assert_called_once_with("lease-id")


def test_multi_site_lease_keeps_leases_when_wait_times_out(mocker):
    mocker.patch("chi.util.TimerProgressBar.wait", return_value=False)
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    for client in clients.values():
        client.lease.create.return_value = _lease_json(status="PENDING")
    leases = _multi_site_lease(mocker, clients)

    with pytest.raises(ServiceError, match="within 300 seconds"):
        leases.submit()

    for client in clients.values():
        client.lease.delete.assert_not_called()


def test_multi_site_lease_wait_stops_when_a_site_errors(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.get.return_value = _lease_json(status="PENDING")
    clients["CHI@TACC"].lease.get.return_value = _lease_json(status="ERROR")
    leases = _multi_site_lease(mocker, clients)
    for lease in leases.leases:
        lease.id = "lease-id"

    leases.wait()

    assert [lease._status for lease in leases.leases] == ["PENDING", "ERROR"]


def test_multi_site_lease_wait_before_submit(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    leases = _multi_site_lease(mocker, clients)

    with pytest.raises(ResourceError, match="submit"):
        leases.wait()


def test_multi_site_lease_shows_submitted_leases(mocker):
    mocker.patch("chi.lease._is_ipynb", return_value=True)
    display = mocker.patch("chi.lease.display")
    mocker.patch("chi.lease.get_project_name", return_value="CHI-123")
    mocker.patch("chi.lease.Lease._is_mine", return_value=True)
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.get.return_value = _lease_json(status="ACTIVE")
    leases = _multi_site_lease(mocker, clients)
    leases.leases[0].id = "lease-id"

    leases.show(type="widget")

    grid = display.call_args.args[0]
    assert grid.data[["Site", "Status"]].values.tolist() == [["CHI@UC", "2-ACTIVE"]]


def test_multi_site_lease_shows_each_lease_as_text(mocker, capsys):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    leases = _multi_site_lease(mocker, clients)

    leases.show(type="text")

    out = capsys.readouterr().out
    assert out.index("CHI@UC") < out.index("CHI@TACC")
    assert out.count("Name: myLease") == 2


def test_get_multi_site_lease(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC", "CHI@NU")
    mocker.patch("chi.context.list_sites", return_value=dict.fromkeys(clients))
    for client in clients.values():
        client.lease.list.return_value = [_lease_json(status="ACTIVE")]
    clients["CHI@NU"].lease.list.return_value = [
        _lease_json(name="other"),
        _lease_json(status="TERMINATED"),
    ]

    leases = get_multi_site_lease("myLease")

    assert [lease.site for lease in leases.leases] == ["CHI@UC", "CHI@TACC"]
    assert leases.end_date == datetime(2021, 1, 2)


def test_multi_site_lease_shortens_leases_when_a_site_refuses(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC", "CHI@NU")
    mocker.patch("chi.context.list_sites", return_value=dict.fromkeys(clients))
    for client in clients.values():
        client.lease.list.return_value = [_lease_json(status="ACTIVE")]
    clients["CHI@NU"].lease.list.return_value = [_lease_json(name="other")]
    clients["CHI@UC"].lease.update.return_value = _lease_json()
    clients["CHI@TACC"].lease.update.side_effect = BlazarClientException(
        "Lease is already as long as allowed"
    )

    leases = get_multi_site_lease("myLease")
    assert [lease.site for lease in leases.leases] == ["CHI@UC", "CHI@TACC"]
    with pytest.raises(BlazarClientException):
        leases.extend(timedelta(days=1))

    assert clients["CHI@UC"].lease.update.call_args_list == [
        mocker.call("lease-id", prolong_for="86400s"),
        mocker.call("lease-id", reduce_by="86400s"),
    ]


def test_multi_site_lease_deletes_at_every_site(mocker):
    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.delete.side_effect = BlazarClientException("Conflict")
    leases = MultiSiteLease("myLease", duration=timedelta(days=1))
    for site in clients:
        lease = Lease(lease_json=_lease_json())
        lease.site = site
        leases.leases.append(lease)

    with pytest.raises(ResourceError, match="CHI@UC: Conflict"):
        leases.delete()

    clients["CHI@TACC"].lease.delete.assert_called_once_with("lease-id")


def test_save_and_load_lease(mocker, tmp_path):
    get = mocker.patch("chi.context.get", return_value="CHI@UC")
    lease_json = _lease_json(status="ACTIVE")
    nodes = {
        "resource_type": "physical:host",
        "min": 2,
        "max": 2,
        "resource_properties": '["==", "$node_type", "compute_skylake"]',
        "hypervisor_properties": "",
        "before_end": "default",
        "on_start": "default",
    }
    lease_json["reservations"] = [
        {**nodes, "id": "res-0", "status": "active", "missing_resources": False},
        {
            "id": "res-1",
            "resource_type": "flavor:instance",
            "flavor_id": "reserved-flavor",
            "amount": 1,
            "affinity": None,
            "vcpus": 2,
            "resource_properties": '{"id": "requested-flavor", "vcpus": 2}',
        },
    ]
    path = tmp_path / "lease.json"

    Lease(lease_json=lease_json).save(path)

    flavor = {
        "resource_type": "flavor:instance",
        "flavor_id": "requested-flavor",
        "amount": 1,
        "affinity": None,
    }
    assert json.loads(path.read_text()) == {
        "name": "myLease",
        "duration": 86400,
        "leases": [{"site": "CHI@UC", "reservations": [nodes, flavor]}],
    }

    clients = _site_clients(mocker, "CHI@UC", "CHI@TACC")
    clients["CHI@UC"].lease.create.return_value = _lease_json()
    get.return_value = "CHI@TACC"
    lease = load_lease(path, start_date=datetime(2021, 2, 1))
    assert (lease.site, lease.id) == ("CHI@UC", None)
    lease.submit(wait_for_active=False)

    create = clients["CHI@UC"].lease.create.call_args.kwargs
    assert (create["start"], create["end"]) == ("2021-02-01 00:00", "2021-02-02 00:00")
    assert create["reservations"] == [nodes, flavor]


def test_save_and_load_multi_site_lease(mocker, tmp_path):
    mocker.patch("chi.lease.utcnow", return_value=datetime(2021, 1, 1))
    leases = _multi_site_lease(mocker, ["CHI@UC", "CHI@TACC"])
    path = tmp_path / "leases.json"

    leases.save(path)
    loaded = load_lease(path)

    assert loaded.end_date == datetime(2021, 1, 2)
    assert [(lease.site, lease.node_reservations) for lease in loaded.leases] == [
        (lease.site, lease.node_reservations) for lease in leases.leases
    ]


def test_save_submitted_network_reservation(tmp_path):
    lease = Lease(lease_json=_lease_json("network"))
    with pytest.raises(CHIValueError, match="network reservation"):
        lease.save(tmp_path / "lease.json")
