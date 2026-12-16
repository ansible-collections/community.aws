# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or
# https://www.gnu.org/licenses/gpl-3.0.txt)

from collections import defaultdict
from unittest.mock import Mock

import pytest

from ansible_collections.community.aws.plugins.modules import elasticache_replication_group
from ansible_collections.community.aws.plugins.modules.elasticache_replication_group import ReplicationGroupManager


@pytest.fixture
def module():
    module = Mock(check_mode=False, fail_json=Mock(side_effect=RuntimeError))
    module.params = defaultdict(lambda: None, replication_group_id="test-rg", wait=False, wait_timeout=1200)
    return module


def describe_group(module, **properties):
    module.client.return_value.describe_replication_groups.return_value = {
        "ReplicationGroups": [{"ReplicationGroupId": "test-rg", "Status": "available", **properties}]
    }


def test_create_valkey(module):
    module.params.update(
        replication_group_id="Test-RG",
        description="Valkey replication group",
        engine="valkey",
        node_type="cache.t3.micro",
        num_cache_clusters=1,
        automatic_failover_enabled=False,
        transit_encryption_enabled=True,
        at_rest_encryption_enabled=True,
        auth_token="example-test-token",
        snapshot_retention_limit=0,
        snapshot_window="04:00-05:00",
        preferred_maintenance_window="sun:05:00-sun:06:00",
        tags={"Application": "test"},
    )
    client = module.client.return_value
    client.describe_replication_groups.return_value = {"ReplicationGroups": []}
    client.create_replication_group.return_value = {"ReplicationGroup": {"Status": "creating"}}

    manager = ReplicationGroupManager(module)

    assert manager.ensure_present() is True
    assert manager.group["Status"] == "creating"
    client.create_replication_group.assert_called_once_with(
        ReplicationGroupId="test-rg",
        ReplicationGroupDescription="Valkey replication group",
        Engine="valkey",
        CacheNodeType="cache.t3.micro",
        NumCacheClusters=1,
        AutomaticFailoverEnabled=False,
        TransitEncryptionEnabled=True,
        AtRestEncryptionEnabled=True,
        AuthToken="example-test-token",
        SnapshotRetentionLimit=0,
        SnapshotWindow="04:00-05:00",
        PreferredMaintenanceWindow="sun:05:00-sun:06:00",
        Tags=[{"Key": "Application", "Value": "test"}],
    )


def test_keeps_disabled_failover_and_multi_az(module):
    module.params.update(automatic_failover_enabled=False, multi_az_enabled=False)
    describe_group(module, AutomaticFailover="disabled", MultiAZ="disabled")
    manager = ReplicationGroupManager(module)

    assert manager.ensure_present() is False
    manager.client.modify_replication_group.assert_not_called()


def test_uses_member_cluster_to_compare_engine_version_and_security_groups(module):
    module.params.update(
        engine_version="7.2",
        security_group_ids=["sg-a", "sg-b"],
        cache_parameter_group_name="default.valkey7",
        preferred_maintenance_window="sun:05:00-sun:06:00",
        snapshot_retention_limit=7,
        snapshot_window="04:00-05:00",
    )
    describe_group(module, MemberClusters=["test-rg-001"], SnapshotRetentionLimit=7, SnapshotWindow="04:00-05:00")
    manager = ReplicationGroupManager(module)
    manager.client.describe_cache_clusters.return_value = {
        "CacheClusters": [
            {
                "EngineVersion": "7.2.6",
                "SecurityGroups": [{"SecurityGroupId": "sg-b"}, {"SecurityGroupId": "sg-a"}],
                "CacheParameterGroup": {"CacheParameterGroupName": "default.valkey7"},
                "PreferredMaintenanceWindow": "sun:05:00-sun:06:00",
            }
        ]
    }

    assert manager.ensure_present() is False
    manager.client.describe_cache_clusters.assert_called_once_with(CacheClusterId="test-rg-001")
    manager.client.list_tags_for_resource.assert_not_called()
    manager.client.modify_replication_group.assert_not_called()


@pytest.mark.parametrize("check_mode", [True, False])
def test_modifies_only_changed_fields(module, check_mode):
    module.check_mode = check_mode
    module.params.update(
        description="new",
        automatic_failover_enabled=True,
        multi_az_enabled=False,
        at_rest_encryption_enabled=True,
        auth_token="example-test-token",
        snapshot_retention_limit=0,
        snapshot_window="04:00-05:00",
        preferred_maintenance_window="sun:05:00-sun:06:00",
    )
    describe_group(
        module,
        Description="old",
        AutomaticFailover="disabled",
        MultiAZ="disabled",
        SnapshotRetentionLimit=7,
        SnapshotWindow="03:00-04:00",
        MemberClusters=["test-rg-001"],
    )
    manager = ReplicationGroupManager(module)
    manager.client.modify_replication_group.return_value = {"ReplicationGroup": {"Status": "modifying"}}
    manager.client.describe_cache_clusters.return_value = {
        "CacheClusters": [{"PreferredMaintenanceWindow": "mon:05:00-mon:06:00"}]
    }

    assert manager.ensure_present() is True
    if check_mode:
        manager.client.modify_replication_group.assert_not_called()
    else:
        manager.client.modify_replication_group.assert_called_once_with(
            ReplicationGroupId="test-rg",
            ApplyImmediately=True,
            ReplicationGroupDescription="new",
            AutomaticFailoverEnabled=True,
            SnapshotRetentionLimit=0,
            SnapshotWindow="04:00-05:00",
            PreferredMaintenanceWindow="sun:05:00-sun:06:00",
        )


@pytest.mark.parametrize(
    "cluster_enabled, snapshot_source, expected_source",
    [(False, None, "test-rg-002"), (False, "test-rg-001", "test-rg-001"), (True, None, None)],
)
def test_enables_backups_with_the_correct_snapshot_source(module, cluster_enabled, snapshot_source, expected_source):
    module.params["snapshot_retention_limit"] = 1
    describe_group(
        module,
        ClusterEnabled=cluster_enabled,
        SnapshotRetentionLimit=0,
        SnapshottingClusterId=snapshot_source,
        NodeGroups=[
            {
                "NodeGroupMembers": [
                    {"CacheClusterId": "test-rg-001", "CurrentRole": "replica"},
                    {"CacheClusterId": "test-rg-002", "CurrentRole": "primary"},
                ]
            }
        ],
    )
    manager = ReplicationGroupManager(module)
    manager.client.modify_replication_group.return_value = {"ReplicationGroup": {"Status": "modifying"}}

    assert manager.ensure_present() is True
    request = dict(ReplicationGroupId="test-rg", ApplyImmediately=True, SnapshotRetentionLimit=1)
    if expected_source:
        request["SnapshottingClusterId"] = expected_source
    manager.client.modify_replication_group.assert_called_once_with(**request)


def test_waits_for_tag_changes_before_modifying_settings(module, monkeypatch):
    monkeypatch.setattr(elasticache_replication_group, "sleep", Mock())
    module.params.update(tags={"Application": "new"}, description="new")
    group = {"ReplicationGroupId": "test-rg", "Status": "available", "ARN": "test-arn", "Description": "old"}
    client = module.client.return_value
    client.describe_replication_groups.side_effect = [
        {"ReplicationGroups": [group]},
        {"ReplicationGroups": [dict(group, Status="modifying")]},
        {"ReplicationGroups": [group]},
    ]
    client.list_tags_for_resource.return_value = {"TagList": [{"Key": "Application", "Value": "old"}]}
    client.modify_replication_group.return_value = {"ReplicationGroup": {"Status": "modifying"}}
    manager = ReplicationGroupManager(module)

    assert manager.ensure_present() is True
    assert [call[0] for call in client.mock_calls] == [
        "describe_replication_groups",
        "list_tags_for_resource",
        "add_tags_to_resource",
        "describe_replication_groups",
        "describe_replication_groups",
        "modify_replication_group",
    ]


@pytest.mark.parametrize(
    "tags, purge_tags, check_mode, changed",
    [
        ({"Application": "new"}, True, False, True),
        ({"Application": "new"}, True, True, True),
        ({"Application": "old"}, False, False, False),
        ({}, True, False, True),
    ],
)
def test_reconciles_tags_without_modifying_group(module, tags, purge_tags, check_mode, changed):
    module.check_mode = check_mode
    module.params.update(tags=tags, purge_tags=purge_tags)
    arn = "arn:aws:elasticache:us-east-1:123456789012:replicationgroup:test-rg"
    describe_group(module, ARN=arn)
    manager = ReplicationGroupManager(module)
    manager.client.list_tags_for_resource.return_value = {
        "TagList": [
            {"Key": "Application", "Value": "old"},
            {"Key": "Extra", "Value": "value"},
            {"Key": "aws:reserved", "Value": "value"},
        ]
    }

    assert manager.ensure_present() is changed
    manager.client.list_tags_for_resource.assert_called_once_with(ResourceName=arn)
    manager.client.modify_replication_group.assert_not_called()
    if changed and not check_mode:
        keys = ["Extra"] if tags else ["Application", "Extra"]
        manager.client.remove_tags_from_resource.assert_called_once_with(ResourceName=arn, TagKeys=keys)
    else:
        manager.client.remove_tags_from_resource.assert_not_called()
    if tags == {"Application": "new"} and not check_mode:
        manager.client.add_tags_to_resource.assert_called_once_with(
            ResourceName=arn, Tags=[{"Key": "Application", "Value": "new"}]
        )
    else:
        manager.client.add_tags_to_resource.assert_not_called()


def test_waits_for_snapshotting_group_before_checking_for_changes(module):
    module.params["wait"] = True
    client = module.client.return_value
    client.describe_replication_groups.side_effect = [
        {"ReplicationGroups": [{"Status": "snapshotting"}]},
        {"ReplicationGroups": [{"Status": "available"}]},
    ]
    manager = ReplicationGroupManager(module)

    assert manager.ensure_present() is False
    assert manager.group["Status"] == "available"
    client.create_replication_group.assert_not_called()


def test_does_not_create_over_failed_group(module):
    describe_group(module, Status="create-failed")
    manager = ReplicationGroupManager(module)

    with pytest.raises(RuntimeError):
        manager.ensure_present()

    module.fail_json.assert_called_once_with(msg="Cannot modify replication group test-rg in status create-failed.")
    manager.client.create_replication_group.assert_not_called()


def test_deletes_failed_group_and_waits_for_absence(module):
    module.params.update(wait=True, retain_primary_cluster=False)
    client = module.client.return_value
    client.describe_replication_groups.side_effect = [
        {"ReplicationGroups": [{"Status": "create-failed"}]},
        {"ReplicationGroups": []},
    ]
    manager = ReplicationGroupManager(module)
    manager.client.delete_replication_group.return_value = {"ReplicationGroup": {"Status": "deleting"}}

    assert manager.ensure_absent() is True
    assert manager.group == {}
    manager.client.delete_replication_group.assert_called_once_with(
        ReplicationGroupId="test-rg", RetainPrimaryCluster=False
    )


def test_delete_waits_through_stale_available_status(module, monkeypatch):
    module.params["wait"] = True
    monkeypatch.setattr(elasticache_replication_group, "sleep", Mock())
    available = {"ReplicationGroups": [{"Status": "available"}]}
    client = module.client.return_value
    client.describe_replication_groups.side_effect = [available, available, {"ReplicationGroups": []}]
    client.delete_replication_group.return_value = {"ReplicationGroup": {"Status": "deleting"}}
    manager = ReplicationGroupManager(module)

    assert manager.ensure_absent() is True
    assert manager.group == {}
