import os
import sys
from unittest.mock import Mock

import pytest
import requests_mock
from oslo_config import cfg

import chi
from chi.exception import CHIValueError


def setup_function():
    chi.reset()


def test_get():
    value = "KEYNAME"
    chi.set("keypair_name", value)
    assert chi.get("keypair_name") == value


def test_get_invalid_key():
    with pytest.raises(cfg.NoSuchOptError):
        chi.get("some_invalid_key")


def test_set():
    values = ["KEYNAME", "KEYNAME2"]
    [chi.set("keypair_name", k) for k in values]
    assert chi.get("keypair_name") == values[-1]


def test_set_invalid_key():
    with pytest.raises(cfg.NoSuchOptError):
        chi.set("some_invalid_key", "foo")


def test_reset():
    value = "KEYNAME"
    chi.set("keypair_name", value)
    chi.reset()
    assert chi.get("keypair_name") is None


def test_session():
    chi.set("auth_url", "AUTH_URL")
    chi.set("token", "TOKEN")
    chi.set("project_name", "PROJECT_NAME")
    chi.set("project_domain_name", "PROJECT_DOMAIN_NAME")
    chi.set("interface", "INTERFACE")
    chi.set("region_name", "REGION_NAME")
    session = chi.session()
    assert session
    assert session.interface == "INTERFACE"
    assert session.region_name == "REGION_NAME"
    auth_plugin = session.session.auth
    assert auth_plugin
    assert auth_plugin.auth_url == "AUTH_URL"
    assert auth_plugin.auth_methods[0].token == "TOKEN"
    assert auth_plugin.project_name == "PROJECT_NAME"
    assert auth_plugin.project_domain_name == "PROJECT_DOMAIN_NAME"


def test_switch_auth_plugin():
    chi.set("auth_type", "v3oidcaccesstoken")
    chi.set("auth_url", "AUTH_URL")
    chi.set("protocol", "PROTOCOL")
    chi.set("access_token", "ACCESS_TOKEN")
    chi.set("identity_provider", "IDENTITY_PROVIDER")
    session = chi.session()
    assert session
    assert session.session.auth.access_token == "ACCESS_TOKEN"
    chi.set("auth_type", "v3token")
    chi.set("token", "TOKEN")
    session = chi.session()
    assert session
    assert session.session.auth.auth_methods[0].token == "TOKEN"


def test_set_auth_params_in_any_order():
    """It should be possible to set auth_type after setting other parameters.

    Any parameters set before setting auth_type should be preserved and used,
    even if the currently selected auth_type does not use those parameters.
    """
    chi.set("auth_url", "AUTH_URL")
    chi.set("application_credential_id", "APPLICATION_CREDENTIAL_ID")
    chi.set("application_credential_secret", "APPLICATION_CREDENTIAL_SECRET")
    chi.set("auth_type", "v3applicationcredential")
    session = chi.session()
    assert session


def test_default_from_env():
    os.environ["OS_AUTH_TYPE"] = "v3password"
    os.environ["OS_USERNAME"] = "USERNAME"
    os.environ["OS_PASSWORD"] = "PASSWORD"
    os.environ["OS_PROJECT_ID"] = "PROJECT_ID"
    chi.reset()
    assert chi.get("auth_type") == "v3password"
    assert chi.get("username") == "USERNAME"
    assert chi.get("password") == "PASSWORD"
    assert chi.get("project_id") == "PROJECT_ID"


def test_use_site():
    with requests_mock.Mocker() as m:
        m.get(
            "https://api.chameleoncloud.org/sites.json",
            json={
                "items": [
                    {
                        "name": "foo",
                        "web": "http://web",
                        "user_support_contact": "help",
                        "site_class": "baremetal",
                    }
                ]
            },
        )
        chi.use_site("foo")
        assert chi.get("auth_url") == "http://web:5000/v3"
        assert chi.get("region_name") == "foo"


def test_use_site_missing_site():
    with requests_mock.Mocker() as m:
        m.get(
            "https://api.chameleoncloud.org/sites.json",
            json={
                "items": [
                    {
                        "name": "foo",
                        "web": "http://web",
                        "user_support_contact": "help",
                        "site_class": "baremetal",
                    }
                ]
            },
        )
        with pytest.raises(ValueError):
            chi.use_site("bar")


def _test_use_site_error_case(**mock_kwargs):
    """Helper function for default error behavior with .use_site"""
    with requests_mock.Mocker() as m:
        chi.set("auth_url", "before_update")
        chi.set("region_name", "before_update")
        m.get("https://api.chameleoncloud.org/sites.json", **mock_kwargs)
        chi.use_site("foo")
        assert chi.get("auth_url") == "before_update"
        assert chi.get("region_name") == "before_update"


def test_use_site_http_error():
    _test_use_site_error_case(status_code=404)


def test_use_site_empty_list():
    with pytest.raises(CHIValueError):
        _test_use_site_error_case(json={"items": []})


def test_use_site_malformed():
    _test_use_site_error_case(json=[])


@pytest.fixture()
def device_auth(mocker, monkeypatch):
    for var in [v for v in os.environ if v.startswith("OS_")]:
        monkeypatch.delenv(var)
    chi.reset()
    plugin = Mock()
    mocker.patch.dict(
        sys.modules, {"ccauth": Mock(plugin=plugin), "ccauth.plugin": plugin}
    )
    chi.set("auth_url", "AUTH_URL")
    return plugin.ChameleonDeviceAuth


def _mock_two_sites(m):
    m.get(
        "https://api.chameleoncloud.org/sites.json",
        json={
            "items": [
                {"name": "foo", "web": "http://foo", "site_class": "baremetal"},
                {"name": "bar", "web": "http://bar", "site_class": "baremetal"},
            ]
        },
    )


def test_session_at_another_site():
    chi.set("auth_type", "v3token")
    chi.set("token", "TOKEN")
    with requests_mock.Mocker() as m:
        _mock_two_sites(m)
        chi.use_site("foo")
        bar = chi.session("bar")

    assert bar.region_name == "bar"
    assert bar.session.auth.auth_url == "http://bar:5000/v3"
    assert chi.session("bar") is bar
    assert chi.session("foo") is chi.session()
    assert chi.session().region_name == "foo"
    assert chi.session().session.auth.auth_url == "http://foo:5000/v3"
    chi.set("project_name", "other")
    assert chi.session("bar") is not bar


def test_session_at_another_site_without_current_site():
    chi.set("auth_type", "v3token")
    chi.set("token", "TOKEN")
    with requests_mock.Mocker() as m:
        _mock_two_sites(m)
        assert chi.session("bar").region_name == "bar"
        with pytest.raises(CHIValueError):
            chi.session("baz")


def test_session_at_another_site_with_device_auth(device_auth):
    chi.use_device_auth()
    with requests_mock.Mocker() as m:
        _mock_two_sites(m)
        chi.session("bar")
    assert device_auth.call_args.kwargs["auth_url"] == "http://bar:5000/v3"
