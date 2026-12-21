import pytest

from chi.hardware import get_nodes


@pytest.fixture()
def two_sites(mocker):
    """A mock Blazar client for each site, used through that site's session"""
    clients = {site: mocker.Mock() for site in ("CHI@UC", "CHI@TACC")}
    for site, client in clients.items():
        client.host.list.return_value = [
            {
                "id": f"{site} host",
                "hypervisor_hostname": f"{site} node",
                "reservable": True,
            }
        ]
    mocker.patch("chi.hardware.session", side_effect=lambda site: site)
    mocker.patch("chi.hardware.blazar", side_effect=lambda session: clients[session])

    def call_api(endpoint):
        if endpoint == "sites":
            return {"items": [{"name": site} for site in clients]}
        site = "CHI@UC" if endpoint.startswith("sites/uc/") else "CHI@TACC"
        return {
            "items": [
                {
                    "uid": f"{site} node",
                    "node_type": "compute_skylake",
                    "architecture": {},
                    "gpu": {},
                }
            ]
        }

    mocker.patch("chi.hardware._call_api", side_effect=call_api)
    return clients


def test_get_nodes_asks_each_sites_blazar(two_sites):
    nodes = get_nodes(all_sites=True)

    assert [(node.site, node.reservable) for node in nodes] == [
        ("CHI@UC", True),
        ("CHI@TACC", True),
    ]


def test_next_free_timeslot_asks_the_nodes_site(two_sites):
    two_sites["CHI@TACC"].host.get_allocation.return_value = None
    node = get_nodes(all_sites=True)[1]

    node.next_free_timeslot()

    two_sites["CHI@TACC"].host.get_allocation.assert_called_once_with("CHI@TACC host")
    two_sites["CHI@UC"].host.get_allocation.assert_not_called()
