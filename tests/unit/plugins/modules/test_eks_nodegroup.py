# This file is part of Ansible
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

from ansible_collections.community.aws.plugins.modules import eks_nodegroup

MODULE = "ansible_collections.community.aws.plugins.modules.eks_nodegroup"


@pytest.fixture
def module():
    result = MagicMock()
    result.params = {
        "nodegroup_name": "workers",
        "cluster_name": "cluster",
        "state": "present",
        "wait": False,
        "wait_timeout": 30,
        "purge_tags": True,
    }
    result.check_mode = False
    result.fail_json.side_effect = SystemExit(1)
    return result


@pytest.mark.parametrize(
    "existing,desired,add,remove",
    [
        ([], [{"key": "dedicated", "effect": "NO_SCHEDULE"}], [{"key": "dedicated", "effect": "NO_SCHEDULE"}], []),
        (
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
            [{"key": "dedicated", "effect": "NO_EXECUTE"}],
            [{"key": "dedicated", "effect": "NO_EXECUTE"}],
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
        ),
        (
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
            [],
            [],
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
        ),
        (
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
            [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
            [],
            [],
        ),
    ],
)
def test_taint_updates(existing, desired, add, remove):
    assert eks_nodegroup._taint_updates(existing, desired) == (add, remove)


@pytest.mark.parametrize(
    "existing,desired,add,remove",
    [
        ({}, {"CostCenter": "engineering"}, {"CostCenter": "engineering"}, []),
        (
            {"team": "platform", "old": "value"},
            {"team": "platform", "CostCenter": "engineering"},
            {"CostCenter": "engineering"},
            ["old"],
        ),
        ({"team": "platform"}, {}, {}, ["team"]),
        ({"team": "platform"}, {"team": "platform"}, {}, []),
    ],
)
def test_labels_update(existing, desired, add, remove):
    assert eks_nodegroup._labels_update(existing, desired) == (add, remove)


def test_update_plan_omitted_options_are_not_compared(module):
    module.params.update(
        node_role=None,
        subnets=None,
        disk_size=None,
        instance_types=None,
        ami_type=None,
        capacity_type=None,
        release_version=None,
        remote_access=None,
        launch_template=None,
        scaling_config=None,
        update_config=None,
        labels=None,
        taints=None,
        tags=None,
    )
    existing = {
        "nodeRole": "arn:aws:iam::123456789012:role/role",
        "subnets": ["subnet-a"],
        "diskSize": 80,
        "instanceTypes": ["m6i.large"],
        "amiType": "AL2023_x86_64_STANDARD",
        "capacityType": "SPOT",
        "scalingConfig": {"minSize": 2, "maxSize": 5, "desiredSize": 3},
        "labels": {"team": "platform"},
        "taints": [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
    }

    assert eks_nodegroup._update_plan(module, existing) == ({}, None, False)


def test_update_plan_compares_immutable_ami_type(module):
    module.params.update(
        ami_type="AL2_x86_64",
        node_role=None,
        subnets=None,
        disk_size=None,
        instance_types=None,
        capacity_type=None,
        release_version=None,
        remote_access=None,
        launch_template=None,
    )
    with pytest.raises(SystemExit):
        eks_nodegroup._update_plan(module, {"amiType": "AL2023_x86_64_STANDARD"})
    module.fail_json.assert_called_once()


def test_update_plan_builds_label_and_taint_updates(module):
    module.params.update(
        node_role=None,
        subnets=None,
        disk_size=None,
        instance_types=None,
        ami_type=None,
        capacity_type=None,
        release_version=None,
        remote_access=None,
        launch_template=None,
        labels={"CostCenter": "engineering"},
        taints=[{"key": "dedicated", "effect": "NO_SCHEDULE"}],
    )
    existing = {
        "labels": {"team": "platform"},
        "taints": [{"key": "old", "effect": "NO_EXECUTE"}],
    }

    config_updates, version_update, tags_changed = eks_nodegroup._update_plan(module, existing)

    assert config_updates == {
        "labels": {"addOrUpdateLabels": {"CostCenter": "engineering"}, "removeLabels": ["team"]},
        "taints": {
            "addOrUpdateTaints": [{"key": "dedicated", "effect": "NO_SCHEDULE"}],
            "removeTaints": [{"key": "old", "effect": "NO_EXECUTE"}],
        },
    }
    assert version_update is None
    assert not tags_changed


def test_update_plan_does_not_snake_case_tag_keys(module):
    module.params.update(
        node_role=None,
        subnets=None,
        disk_size=None,
        instance_types=None,
        ami_type=None,
        capacity_type=None,
        release_version=None,
        remote_access=None,
        launch_template=None,
        scaling_config=None,
        update_config=None,
        labels=None,
        taints=None,
        tags={"CostCenter": "engineering"},
    )
    with patch(MODULE + ".compare_aws_tags", return_value=({"CostCenter": "engineering"}, [])):
        assert eks_nodegroup._update_plan(module, {"tags": {}}) == ({}, None, True)


def test_create_params_preserves_label_and_tag_keys(module):
    module.params.update(
        node_role="arn:aws:iam::123456789012:role/role",
        subnets=["subnet-a"],
        labels={"CostCenter": "engineering"},
        tags={"CostCenter": "engineering"},
        taints=[{"key": "dedicated", "effect": "NO_SCHEDULE"}],
        scaling_config={"min_size": 1, "max_size": 3, "desired_size": 2},
    )

    params = eks_nodegroup._create_params(module)

    assert params["labels"] == {"CostCenter": "engineering"}
    assert params["tags"] == {"CostCenter": "engineering"}
    assert params["taints"] == [{"key": "dedicated", "effect": "NO_SCHEDULE"}]
    assert params["scalingConfig"] == {"minSize": 1, "maxSize": 3, "desiredSize": 2}
    assert params["clientRequestToken"]


def test_create_check_mode_does_not_call_api(module):
    module.params.update(node_role="role", subnets=["subnet-a"])
    module.check_mode = True
    client = MagicMock()

    result = eks_nodegroup._create(client, module)

    assert result == {
        "changed": True,
        "msg": "Check mode: would have created node group.",
        "nodegroup": {},
    }
    client.create_nodegroup.assert_not_called()


def test_create_real_waits_and_returns_described_nodegroup(module):
    module.params.update(node_role="role", subnets=["subnet-a"], wait=True)
    client = MagicMock()
    created = {"nodegroupName": "workers", "status": "CREATING"}
    active = {"nodegroupName": "workers", "status": "ACTIVE", "tags": {"CostCenter": "1"}}
    with patch(MODULE + ".create_nodegroup", return_value=created) as create, patch(
        MODULE + "._wait_for_nodegroup_status"
    ) as wait, patch(MODULE + "._describe", return_value=active):
        result = eks_nodegroup._create(client, module)

    create.assert_called_once()
    wait.assert_called_once_with(client, module, eks_nodegroup._ACTIVE_WAITER)
    assert result["changed"]
    assert result["msg"] == "Node group created."
    assert result["nodegroup"]["nodegroup_name"] == "workers"
    assert result["nodegroup"]["tags"] == {"CostCenter": "1"}


def test_create_requires_node_role_and_subnets(module):
    module.params["node_role"] = None
    with pytest.raises(SystemExit):
        eks_nodegroup._create(MagicMock(), module)
    module.fail_json.assert_called_once_with(
        msg="Options node_role and subnets are required when creating a node group."
    )


def test_create_requires_complete_scaling_config(module):
    module.params.update(node_role="role", subnets=["subnet-a"], scaling_config={"desired_size": 2})
    with pytest.raises(SystemExit):
        eks_nodegroup._create(MagicMock(), module)
    module.fail_json.assert_called_once()


def test_create_requires_launch_template_id_or_name(module):
    module.params.update(node_role="role", subnets=["subnet-a"], launch_template={"version": "2"})
    with pytest.raises(SystemExit):
        eks_nodegroup._create_params(module)
    module.fail_json.assert_called_once_with(msg="Specify either launch_template.id or launch_template.name.")


def test_nodegroup_status_check_waits_for_busy_nodegroup(module):
    module.params.update(state="present")
    client = MagicMock()
    with patch(MODULE + "._wait_for_nodegroup_status") as wait, patch(
        MODULE + "._describe", return_value={"status": "ACTIVE"}
    ):
        result = eks_nodegroup._nodegroup_status_check(client, module, {"status": "UPDATING"}, has_changes=True)

    assert result == {"status": "ACTIVE"}
    wait.assert_called_once_with(client, module, eks_nodegroup._ACTIVE_WAITER, force=True)


def test_nodegroup_status_check_does_not_wait_when_busy_but_unchanged(module):
    with patch(MODULE + "._wait_for_nodegroup_status") as wait:
        result = eks_nodegroup._nodegroup_status_check(MagicMock(), module, {"status": "CREATING"}, has_changes=False)

    wait.assert_not_called()
    assert result == {"status": "CREATING"}


@pytest.mark.parametrize("status", ["CREATE_FAILED", "DELETE_FAILED"])
def test_nodegroup_status_check_fails_for_failed_nodegroup(module, status):
    with pytest.raises(SystemExit):
        eks_nodegroup._nodegroup_status_check(MagicMock(), module, {"status": status}, has_changes=False)
    module.fail_json.assert_called_once()


def test_nodegroup_status_check_fails_when_present_and_deleting(module):
    with pytest.raises(SystemExit):
        eks_nodegroup._nodegroup_status_check(MagicMock(), module, {"status": "DELETING"}, has_changes=False)
    module.fail_json.assert_called_once()


def test_ensure_absent_not_found(module):
    assert eks_nodegroup._ensure_absent(MagicMock(), module, None) == {
        "changed": False,
        "msg": "Node group workers does not exist.",
        "nodegroup": {},
    }


def test_ensure_absent_check_mode_does_not_delete(module):
    module.params["state"] = "absent"
    module.check_mode = True
    client = MagicMock()

    result = eks_nodegroup._ensure_absent(client, module, {"status": "ACTIVE"})

    assert result["changed"]
    assert result["msg"].startswith("Check mode: would have ")
    client.delete_nodegroup.assert_not_called()


def test_update_check_mode_does_not_make_changes(module):
    module.check_mode = True
    nodegroup = {"nodegroupArn": "arn:nodegroup", "tags": {}}
    with patch(MODULE + "._update_plan", return_value=({}, None, True)):
        result = eks_nodegroup._update(MagicMock(), module, nodegroup)

    assert result["changed"]
    assert result["msg"].startswith("Check mode: would have ")


def test_update_noop_reports_current_resource(module):
    nodegroup = {"nodegroupName": "workers", "status": "ACTIVE"}
    with patch(MODULE + "._update_plan", return_value=({}, None, False)):
        result = eks_nodegroup._update(MagicMock(), module, nodegroup)

    assert result == {
        "changed": False,
        "msg": "Node group is up to date.",
        "nodegroup": {"nodegroup_name": "workers", "status": "ACTIVE", "tags": {}, "labels": {}},
    }


def test_update_config_waits_and_returns_fresh_resource(module):
    client = MagicMock()
    before = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers"}
    after = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers", "status": "ACTIVE"}
    with patch(MODULE + "._update_plan", return_value=({"scalingConfig": {"desiredSize": 3}}, None, False)), patch(
        MODULE + ".update_nodegroup_config", return_value={"id": "update-1"}
    ) as update, patch(MODULE + "._wait_for_nodegroup_update") as wait, patch(
        MODULE + "._describe", return_value=after
    ):
        result = eks_nodegroup._update(client, module, before)

    update.assert_called_once_with(client, "cluster", "workers", scalingConfig={"desiredSize": 3})
    wait.assert_called_once_with(client, module, "update-1")
    assert result["changed"]
    assert result["nodegroup"]["status"] == "ACTIVE"


def test_update_launch_template_version(module):
    client = MagicMock()
    before = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers"}
    after = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers", "status": "ACTIVE"}
    launch_template = {"id": "lt-123", "version": "2"}
    with patch(MODULE + "._update_plan", return_value=({}, launch_template, False)), patch(
        MODULE + ".update_nodegroup_version", return_value={"id": "update-2"}
    ) as update, patch(MODULE + "._wait_for_nodegroup_update"), patch(MODULE + "._describe", return_value=after):
        result = eks_nodegroup._update(client, module, before)

    update.assert_called_once_with(client, "cluster", "workers", launchTemplate=launch_template)
    assert result["changed"]


def test_update_tags_uses_shared_helper(module):
    client = MagicMock()
    before = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers", "tags": {}}
    after = {"nodegroupArn": "arn:nodegroup", "nodegroupName": "workers", "tags": {"CostCenter": "1"}}
    module.params.update(tags={"CostCenter": "1"})
    with patch(MODULE + "._update_plan", return_value=({}, None, True)), patch(
        MODULE + ".ensure_eks_tags"
    ) as ensure, patch(MODULE + "._describe", return_value=after):
        result = eks_nodegroup._update(client, module, before)

    ensure.assert_called_once_with(client, "arn:nodegroup", {}, {"CostCenter": "1"}, purge_tags=True)
    assert result["nodegroup"]["tags"] == {"CostCenter": "1"}


def test_delete_real_waits_when_requested(module):
    module.params.update(state="absent", wait=True)
    client = MagicMock()
    with patch(MODULE + ".delete_nodegroup", return_value=True) as delete, patch(
        MODULE + "._wait_for_nodegroup_status"
    ) as wait:
        result = eks_nodegroup._ensure_absent(client, module, {"status": "ACTIVE"})

    delete.assert_called_once_with(client, "cluster", "workers")
    wait.assert_called_once_with(client, module, eks_nodegroup._DELETED_WAITER)
    assert result == {
        "changed": True,
        "msg": "Node group workers deleted.",
        "nodegroup": {},
    }


def test_delete_already_deleting_respects_wait(module):
    module.params.update(state="absent", wait=False)
    client = MagicMock()
    with patch(MODULE + "._wait_for_nodegroup_status") as wait:
        result = eks_nodegroup._ensure_absent(client, module, {"status": "DELETING"})

    wait.assert_called_once_with(client, module, eks_nodegroup._DELETED_WAITER)
    assert result["changed"] is False


def test_wait_for_nodegroup_status_does_not_wait_when_disabled(module):
    client = MagicMock()
    module.params["wait"] = False

    eks_nodegroup._wait_for_nodegroup_status(client, module, eks_nodegroup._ACTIVE_WAITER)

    client.get_waiter.assert_not_called()


def test_wait_for_nodegroup_update_fails_with_reported_error(module):
    from botocore.exceptions import WaiterError

    waiter = MagicMock()
    waiter.wait.side_effect = WaiterError(
        "nodegroup_update_complete",
        "Update failed",
        {"update": {"status": "Failed", "errors": [{"errorMessage": "launch template rejected"}]}},
    )
    with patch(MODULE + ".waiter_factory.get_waiter", return_value=waiter):
        with pytest.raises(SystemExit):
            eks_nodegroup._wait_for_nodegroup_update(MagicMock(), module, "update-1")

    module.fail_json.assert_called_once()
    assert "launch template rejected" in module.fail_json.call_args.kwargs["msg"]


def test_degraded_nodegroup_warns(module):
    with patch(MODULE + "._update", return_value={"changed": False}) as update:
        result = eks_nodegroup._ensure_present(MagicMock(), module, {"status": "DEGRADED", "health": {"issues": []}})

    module.warn.assert_called_once()
    update.assert_called_once()
    assert result == {"changed": False}


def test_waiter_definition_handles_update_success_and_failures():
    waiters = eks_nodegroup.waiter_factory._waiter_model_data
    acceptors = waiters["nodegroup_update_complete"]["acceptors"]

    assert {acceptor["expected"] for acceptor in acceptors} == {"Successful", "Failed", "Cancelled"}
    assert [acceptor["state"] for acceptor in acceptors] == ["success", "failure", "failure"]


def test_ready_waiter_accepts_degraded_and_fails_terminal_states():
    acceptors = eks_nodegroup.waiter_factory._waiter_model_data["nodegroup_ready"]["acceptors"]
    expected = {(acceptor["expected"], acceptor["state"]) for acceptor in acceptors}

    assert ("ACTIVE", "success") in expected
    assert ("DEGRADED", "success") in expected
    assert ("CREATE_FAILED", "failure") in expected
    assert ("DELETE_FAILED", "failure") in expected
    assert ("DELETING", "failure") in expected


class _ArgumentSpecCaptured(Exception):
    pass


class _CapturingModule:
    argument_spec = None

    def __init__(self, argument_spec, **kwargs):
        _CapturingModule.argument_spec = argument_spec
        raise _ArgumentSpecCaptured()


def test_argument_spec_contains_current_ami_types_and_aliases(monkeypatch):
    monkeypatch.setattr(eks_nodegroup, "AnsibleAWSModule", _CapturingModule)
    with pytest.raises(_ArgumentSpecCaptured):
        eks_nodegroup.main()

    spec = _CapturingModule.argument_spec
    assert "AL2023_x86_64_STANDARD" in spec["ami_type"]["choices"]
    assert "WINDOWS_FULL_2025_x86_64" in spec["ami_type"]["choices"]
    assert spec["nodegroup_name"]["aliases"] == ["name"]
    assert spec["scaling_config"].get("default") is None
    assert spec["labels"].get("default") is None
