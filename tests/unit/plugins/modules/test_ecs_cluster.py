# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.modules import ecs_cluster

module_name = "ansible_collections.community.aws.plugins.modules.ecs_cluster"

NAME = "my-cluster"
ARN = "arn:aws:ecs:eu-west-1:123456789012:cluster/my-cluster"


class AnsibleExitJson(Exception):
    def __init__(self, kwargs):
        super().__init__()
        self.kwargs = kwargs


class AnsibleFailJson(AnsibleExitJson):
    pass


def _raise(exc_class):
    def raiser(**kwargs):
        raise exc_class(kwargs)

    return raiser


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = dict(
        name=NAME,
        state="present",
        delay=10,
        repeat=2,
        purge_capacity_providers=True,
        capacity_providers=None,
        capacity_provider_strategy=None,
        tags=None,
        purge_tags=True,
    )
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    return module


def _cluster(**overrides):
    cluster = dict(
        clusterName=NAME,
        clusterArn=ARN,
        status="ACTIVE",
        registeredContainerInstancesCount=0,
        capacityProviders=[],
        defaultCapacityProviderStrategy=[],
        tags={},
    )
    cluster.update(overrides)
    return cluster


def _strategy(**params):
    return [dict(capacity_provider="FARGATE", weight=None, base=0, **params)]


def _run(func, *args):
    with pytest.raises(AnsibleExitJson) as exc:
        func(*args)
    return exc.value.kwargs


# Diff logic


def test_desired_strategy_applies_api_defaults(module):
    module.params["capacity_provider_strategy"] = [
        dict(capacity_provider="FARGATE", weight=None, base=None),
        dict(capacity_provider="FARGATE_SPOT", weight=5, base=1),
    ]

    assert ecs_cluster._desired_strategy(module) == [
        dict(capacityProvider="FARGATE", weight=0, base=0),
        dict(capacityProvider="FARGATE_SPOT", weight=5, base=1),
    ]


def test_desired_strategy_unset(module):
    assert ecs_cluster._desired_strategy(module) == []


def test_unset_weight_is_idempotent(module):
    module.params["capacity_providers"] = ["FARGATE"]
    module.params["capacity_provider_strategy"] = _strategy()
    cluster = _cluster(
        capacityProviders=["FARGATE"],
        defaultCapacityProviderStrategy=[dict(capacityProvider="FARGATE", weight=0, base=0)],
    )

    assert ecs_cluster._ensure_capacity_providers(MagicMock(), module, cluster) is None


def test_provider_order_is_ignored(module):
    module.params["capacity_providers"] = ["FARGATE_SPOT", "FARGATE"]
    cluster = _cluster(capacityProviders=["FARGATE", "FARGATE_SPOT"])

    assert ecs_cluster._ensure_capacity_providers(MagicMock(), module, cluster) is None


@patch(module_name + ".update_cluster_capacity_providers")
def test_purge_false_leaves_providers_alone(m_update, module):
    module.params["purge_capacity_providers"] = False
    module.params["capacity_providers"] = ["FARGATE"]
    cluster = _cluster(capacityProviders=["FARGATE_SPOT"])

    assert ecs_cluster._ensure_capacity_providers(MagicMock(), module, cluster) is None
    m_update.assert_not_called()
    assert cluster["capacityProviders"] == ["FARGATE_SPOT"]


@pytest.mark.parametrize(
    "providers,strategy,existing_providers,existing_strategy",
    [
        (["FARGATE"], None, [], []),
        ([], None, ["FARGATE"], [dict(capacityProvider="FARGATE", weight=1, base=0)]),
        (["FARGATE"], _strategy(), ["FARGATE"], [dict(capacityProvider="FARGATE", weight=1, base=0)]),
    ],
)
@patch(module_name + ".update_cluster_capacity_providers")
def test_ensure_capacity_providers_updates(
    m_update, module, providers, strategy, existing_providers, existing_strategy
):
    module.params["capacity_providers"] = providers
    module.params["capacity_provider_strategy"] = strategy
    cluster = _cluster(capacityProviders=existing_providers, defaultCapacityProviderStrategy=existing_strategy)
    client = MagicMock()

    change = ecs_cluster._ensure_capacity_providers(client, module, cluster)

    assert change
    m_update.assert_called_once_with(client, NAME, providers, ecs_cluster._desired_strategy(module))
    assert cluster["capacityProviders"] == providers


# Check mode


@patch(module_name + ".update_cluster_capacity_providers")
@patch(module_name + ".tag_cluster")
@patch(module_name + ".untag_cluster")
def test_ensure_helpers_check_mode_do_not_write(m_untag, m_tag, m_update, module):
    module.check_mode = True
    module.params["capacity_providers"] = ["FARGATE"]
    module.params["tags"] = {"new": "1"}
    cluster = _cluster(tags={"old": "1"})

    assert ecs_cluster._ensure_capacity_providers(MagicMock(), module, cluster)
    assert ecs_cluster._ensure_tags(MagicMock(), module, cluster)
    m_update.assert_not_called()
    m_tag.assert_not_called()
    m_untag.assert_not_called()
    assert cluster["tags"] == {"new": "1"}


@patch(module_name + ".create_cluster")
def test_create_cluster_check_mode_returns_requested(m_create, module):
    module.check_mode = True
    module.params["capacity_providers"] = ["FARGATE"]
    module.params["capacity_provider_strategy"] = _strategy()
    module.params["tags"] = {"a": "b"}

    cluster = ecs_cluster._create_cluster(MagicMock(), module)

    m_create.assert_not_called()
    assert cluster == dict(
        clusterName=NAME,
        capacityProviders=["FARGATE"],
        defaultCapacityProviderStrategy=[dict(capacityProvider="FARGATE", weight=0, base=0)],
        tags={"a": "b"},
    )


@patch(module_name + ".create_cluster")
def test_create_cluster_params(m_create, module):
    module.params["capacity_providers"] = ["FARGATE"]
    module.params["capacity_provider_strategy"] = _strategy()
    module.params["tags"] = {"a": "b"}
    client = MagicMock()

    ecs_cluster._create_cluster(client, module)

    m_create.assert_called_once_with(
        client,
        clusterName=NAME,
        capacityProviders=["FARGATE"],
        defaultCapacityProviderStrategy=[dict(capacityProvider="FARGATE", weight=0, base=0)],
        tags=[dict(key="a", value="b")],
    )


@patch(module_name + ".create_cluster")
def test_create_cluster_minimal_params(m_create, module):
    client = MagicMock()

    ecs_cluster._create_cluster(client, module)

    m_create.assert_called_once_with(client, clusterName=NAME)


@patch(module_name + ".get_cluster")
@patch(module_name + ".create_cluster")
def test_ensure_present_creates(m_create, m_get, module):
    m_get.return_value = _cluster()

    result = _run(ecs_cluster.ensure_present, MagicMock(), module, None)

    m_create.assert_called_once()
    assert result["changed"] is True
    assert result["msg"] == f"Created cluster {NAME}."
    assert result["cluster"] == m_get.return_value


@patch(module_name + ".get_cluster")
@patch(module_name + ".create_cluster")
def test_ensure_present_check_mode_create(m_create, m_get, module):
    module.check_mode = True

    result = _run(ecs_cluster.ensure_present, MagicMock(), module, None)

    m_create.assert_not_called()
    m_get.assert_not_called()
    assert result["changed"] is True
    assert result["msg"].startswith("Check mode: would have created cluster")
    assert result["cluster"]["clusterName"] == NAME


@patch(module_name + ".get_cluster")
@patch(module_name + ".create_cluster")
def test_ensure_present_recreates_inactive(m_create, m_get, module):
    m_get.return_value = _cluster()

    result = _run(ecs_cluster.ensure_present, MagicMock(), module, _cluster(status="INACTIVE"))

    m_create.assert_called_once()
    assert result["changed"] is True


@patch(module_name + ".update_cluster_capacity_providers")
def test_ensure_present_no_change(m_update, module):
    cluster = _cluster()

    result = _run(ecs_cluster.ensure_present, MagicMock(), module, cluster)

    m_update.assert_not_called()
    assert result == dict(changed=False, msg=f"No changes needed for cluster {NAME}.", cluster=cluster)


@patch(module_name + ".get_cluster")
@patch(module_name + ".update_cluster_capacity_providers")
def test_ensure_present_updates_and_rereads(m_update, m_get, module):
    module.params["capacity_providers"] = ["FARGATE"]
    m_get.return_value = _cluster(capacityProviders=["FARGATE"])

    result = _run(ecs_cluster.ensure_present, MagicMock(), module, _cluster())

    assert result["changed"] is True
    assert result["cluster"] == m_get.return_value
    assert "capacity providers" in result["msg"]


# Tags


@patch(module_name + ".tag_cluster")
@patch(module_name + ".untag_cluster")
def test_ensure_tags_unset(m_untag, m_tag, module):
    assert ecs_cluster._ensure_tags(MagicMock(), module, _cluster(tags={"a": "b"})) is None
    m_tag.assert_not_called()
    m_untag.assert_not_called()


@pytest.mark.parametrize(
    "current,desired,purge,added,removed,expected",
    [
        ({"a": "1"}, {"a": "1"}, True, None, None, None),
        ({"a": "1"}, {"b": "2"}, True, {"b": "2"}, ["a"], {"b": "2"}),
        ({"a": "1"}, {"b": "2"}, False, {"b": "2"}, None, {"a": "1", "b": "2"}),
        ({"a": "1"}, {}, True, None, ["a"], {}),
        ({"a": "1"}, {}, False, None, None, None),
        ({"a": "1"}, {"a": "2"}, False, {"a": "2"}, None, {"a": "2"}),
    ],
)
@patch(module_name + ".tag_cluster")
@patch(module_name + ".untag_cluster")
def test_ensure_tags(m_untag, m_tag, module, current, desired, purge, added, removed, expected):
    module.params["tags"] = desired
    module.params["purge_tags"] = purge
    cluster = _cluster(tags=current)
    client = MagicMock()

    change = ecs_cluster._ensure_tags(client, module, cluster)

    assert (change is not None) is (expected is not None)
    if added:
        m_tag.assert_called_once_with(client, ARN, added)
    else:
        m_tag.assert_not_called()
    if removed:
        m_untag.assert_called_once_with(client, ARN, removed)
    else:
        m_untag.assert_not_called()
    if expected is not None:
        assert cluster["tags"] == expected


# Status check


@pytest.mark.parametrize("status", ["PROVISIONING", "DEPROVISIONING", "FAILED"])
def test_status_check_present_fails(module, status):
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_cluster._ecs_cluster_status_check(module, _cluster(status=status))

    assert status in exc.value.kwargs["msg"]
    assert exc.value.kwargs["changed"] is False


@pytest.mark.parametrize("status", ["ACTIVE", "INACTIVE"])
def test_status_check_present_continues(module, status):
    ecs_cluster._ecs_cluster_status_check(module, _cluster(status=status))


def test_status_check_missing_and_has_instances(module):
    ecs_cluster._ecs_cluster_status_check(module, None)
    module.params["state"] = "has_instances"
    ecs_cluster._ecs_cluster_status_check(module, _cluster(status="FAILED"))


@pytest.mark.parametrize("status", ["INACTIVE", "DEPROVISIONING"])
def test_status_check_absent_is_a_no_op(module, status):
    module.params["state"] = "absent"
    cluster = _cluster(status=status)

    result = _run(ecs_cluster._ecs_cluster_status_check, module, cluster)

    assert result["changed"] is False
    assert result["cluster"] == cluster


def test_status_check_absent_provisioning_fails(module):
    module.params["state"] = "absent"

    with pytest.raises(AnsibleFailJson):
        ecs_cluster._ecs_cluster_status_check(module, _cluster(status="PROVISIONING"))


@pytest.mark.parametrize("status", ["ACTIVE", "FAILED"])
def test_status_check_absent_continues(module, status):
    module.params["state"] = "absent"
    ecs_cluster._ecs_cluster_status_check(module, _cluster(status=status))


# Absent


def test_ensure_absent_missing(module):
    result = _run(ecs_cluster.ensure_absent, MagicMock(), module, None)

    assert result == dict(changed=False, msg=f"Cluster {NAME} does not exist.", cluster={})


@patch(module_name + ".delete_cluster")
def test_ensure_absent_check_mode(m_delete, module):
    module.check_mode = True

    result = _run(ecs_cluster.ensure_absent, MagicMock(), module, _cluster())

    m_delete.assert_not_called()
    assert result["changed"] is True
    assert result["msg"].startswith("Check mode: would have deleted")


@patch(module_name + ".delete_cluster")
def test_ensure_absent_deletes(m_delete, module):
    client = MagicMock()
    cluster = _cluster()

    result = _run(ecs_cluster.ensure_absent, client, module, cluster)

    m_delete.assert_called_once_with(client, NAME)
    assert result == dict(changed=True, msg=f"Deleted cluster {NAME}.", cluster=cluster)


# has_instances


@patch(module_name + ".time.sleep")
@patch(module_name + ".get_cluster")
def test_wait_immediate_success(m_get, m_sleep, module):
    result = _run(
        ecs_cluster.wait_for_cluster_instances, MagicMock(), module, _cluster(registeredContainerInstancesCount=1)
    )

    assert result["changed"] is False
    m_get.assert_not_called()
    m_sleep.assert_not_called()


@patch(module_name + ".time.sleep")
@patch(module_name + ".get_cluster")
def test_wait_success_after_retries(m_get, m_sleep, module):
    m_get.side_effect = [_cluster(), _cluster(registeredContainerInstancesCount=2)]

    result = _run(ecs_cluster.wait_for_cluster_instances, MagicMock(), module, _cluster())

    assert result["cluster"]["registeredContainerInstancesCount"] == 2
    assert m_sleep.call_count == 2
    m_sleep.assert_called_with(10)


@patch(module_name + ".time.sleep")
@patch(module_name + ".get_cluster")
def test_wait_timeout(m_get, m_sleep, module):
    m_get.return_value = _cluster()

    with pytest.raises(AnsibleFailJson) as exc:
        ecs_cluster.wait_for_cluster_instances(MagicMock(), module, _cluster())

    assert "still zero after 2 tries of 10 seconds" in exc.value.kwargs["msg"]
    assert m_get.call_count == 2


@patch(module_name + ".time.sleep")
@patch(module_name + ".get_cluster")
def test_wait_no_repeat_fails_without_sleeping(m_get, m_sleep, module):
    module.params["repeat"] = 0

    with pytest.raises(AnsibleFailJson):
        ecs_cluster.wait_for_cluster_instances(MagicMock(), module, _cluster())

    m_sleep.assert_not_called()
    m_get.assert_not_called()


def test_wait_missing_cluster(module):
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_cluster.wait_for_cluster_instances(MagicMock(), module, None)

    assert exc.value.kwargs["cluster"] == {}


@patch(module_name + ".time.sleep")
@patch(module_name + ".get_cluster")
def test_wait_cluster_deleted_while_waiting(m_get, m_sleep, module):
    m_get.return_value = None

    with pytest.raises(AnsibleFailJson) as exc:
        ecs_cluster.wait_for_cluster_instances(MagicMock(), module, _cluster())

    assert "not found" in exc.value.kwargs["msg"]


# main


@pytest.fixture(name="main_mocks")
def fixture_main_mocks(module):
    with patch(module_name + ".AnsibleAWSModule", return_value=module), patch(
        module_name + ".get_cluster"
    ) as m_get, patch(module_name + ".ensure_present") as m_present, patch(
        module_name + ".ensure_absent"
    ) as m_absent, patch(
        module_name + ".wait_for_cluster_instances"
    ) as m_wait:
        yield module, m_get, m_present, m_absent, m_wait


@pytest.mark.parametrize("state,index", [("present", 2), ("absent", 3), ("has_instances", 4)])
def test_main_dispatches(main_mocks, state, index):
    module = main_mocks[0]
    module.params["state"] = state

    ecs_cluster.main()

    main_mocks[index].assert_called_once()


def test_main_client_error(main_mocks):
    module, m_get = main_mocks[:2]
    m_get.side_effect = botocore.exceptions.BotoCoreError()

    ecs_cluster.main()

    module.fail_json_aws.assert_called_once()


def test_main_ecs_error(main_mocks):
    module, m_get = main_mocks[:2]
    m_get.side_effect = ecs_cluster.AnsibleAWSError(message="boom")

    ecs_cluster.main()

    module.fail_json_aws_error.assert_called_once()
