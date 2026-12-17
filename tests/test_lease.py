from datetime import datetime, timedelta

import pytest

from chi.lease import Lease, get_lease, leases_dataframe, list_leases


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
    get = mocker.patch("chi.context.get", return_value="CHI@UC")
    lease = Lease(lease_json=_lease_json())
    get.return_value = "CHI@TACC"

    lease.delete()

    uc.delete.assert_called_once_with("lease-id")
    assert not clients["CHI@TACC"].mock_calls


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
