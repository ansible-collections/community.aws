#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: elasticache_replication_group
version_added: 13.0.0
short_description: Manage ElastiCache replication groups
description:
  - Create, modify, and delete Amazon ElastiCache replication groups for Valkey and Redis OSS.
author:
  - Johno Crawford (@johnou)
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
options:
  replication_group_id:
    description:
      - Identifier of the replication group. The module converts it to lowercase.
    type: str
    required: true
    aliases: [name]
  state:
    description:
      - Whether the replication group should exist.
    type: str
    choices: [present, absent]
    default: present
  description:
    description:
      - Description of the replication group. Required when creating a group.
    type: str
  engine:
    description:
      - Cache engine to use when creating a replication group.
    type: str
    choices: [redis, valkey]
    default: redis
  engine_version:
    description:
      - Cache engine version. A major or minor version matches an installed patch release of that version.
    type: str
  node_type:
    description:
      - Cache node type. Required when creating a group.
    type: str
  num_cache_clusters:
    description:
      - Number of cache clusters to create for a group with cluster mode disabled.
    type: int
  num_node_groups:
    description:
      - Number of shards to create for a group with cluster mode enabled.
    type: int
  replicas_per_node_group:
    description:
      - Number of read replicas per shard when creating a group with cluster mode enabled.
    type: int
  cluster_mode:
    description:
      - Cluster mode to use when creating a group.
    type: str
    choices: [enabled, disabled]
  automatic_failover_enabled:
    description:
      - Whether to promote a replica to primary when the primary fails.
    type: bool
  multi_az_enabled:
    description:
      - Whether to enable Multi-AZ for the replication group.
    type: bool
  transit_encryption_enabled:
    description:
      - Whether to enable in-transit encryption.
      - To enable encryption on an existing group, also set O(transit_encryption_mode=preferred).
    type: bool
  transit_encryption_mode:
    description:
      - Use V(preferred) to allow encrypted and unencrypted connections, or V(required) to require encryption.
      - For an existing group, change to V(preferred) before changing to V(required).
    type: str
    choices: [preferred, required]
  at_rest_encryption_enabled:
    description:
      - Whether to enable encryption at rest when creating the replication group.
    type: bool
  auth_token:
    description:
      - AUTH token to set when creating the replication group.
      - Requires O(transit_encryption_enabled=true).
    type: str
  cache_parameter_group_name:
    description:
      - Name of the cache parameter group to associate with the replication group.
    type: str
  cache_subnet_group_name:
    description:
      - Name of the cache subnet group to use when creating the replication group.
    type: str
  cache_security_groups:
    description:
      - Names of cache security groups to associate with the replication group.
    type: list
    elements: str
  security_group_ids:
    description:
      - IDs of VPC security groups to associate with the replication group.
    type: list
    elements: str
  port:
    description:
      - Port on which cache nodes listen. Used when creating the group.
    type: int
  snapshot_retention_limit:
    description:
      - Number of days to retain automatic snapshots. Set to V(0) to disable automatic snapshots.
    type: int
  snapshot_window:
    description:
      - Daily UTC time range for automatic snapshots, in C(hh:mm-hh:mm) format.
    type: str
  preferred_maintenance_window:
    description:
      - Weekly UTC time range for maintenance, in C(ddd:hh:mm-ddd:hh:mm) format.
    type: str
  retain_primary_cluster:
    description:
      - Whether to retain the primary cache cluster when deleting the replication group.
    type: bool
  wait:
    description:
      - Wait for the replication group to become available or finish deleting.
      - Set to V(false) to skip waiting for the final operation to finish.
      - When changing tags and settings together, the module waits for tagging before submitting the settings update.
      - For a group that is creating, modifying, or snapshotting, rerun the task once the group is available.
    type: bool
    default: true
  wait_timeout:
    description:
      - Maximum number of seconds to wait for each operation.
    type: int
    default: 1200
seealso:
  - module: community.aws.elasticache
  - module: community.aws.elasticache_parameter_group
"""

EXAMPLES = r"""
- name: Create a Valkey replication group
  community.aws.elasticache_replication_group:
    replication_group_id: app-cache
    description: Application cache
    engine: valkey
    node_type: cache.t4g.small
    num_cache_clusters: 1
    cache_subnet_group_name: application-cache-subnets
    security_group_ids:
      - sg-0123456789abcdef0
    transit_encryption_enabled: true
    at_rest_encryption_enabled: true

- name: Set snapshot and maintenance windows
  community.aws.elasticache_replication_group:
    replication_group_id: app-cache
    snapshot_retention_limit: 7
    snapshot_window: "04:00-05:00"
    preferred_maintenance_window: "sun:05:00-sun:06:00"
    tags:
      Application: shared

- name: Delete a replication group
  community.aws.elasticache_replication_group:
    replication_group_id: app-cache
    state: absent
"""

RETURN = r"""
replication_group:
  description: Replication group details. An empty dictionary when the group does not exist.
  returned: always
  type: dict
  contains:
    replication_group_id:
      description: Identifier of the replication group.
      returned: when the replication group exists
      type: str
      sample: app-cache
    status:
      description: Current status of the replication group.
      returned: when the replication group exists
      type: str
      sample: available
    member_clusters:
      description: Identifiers of the cache clusters in the replication group.
      returned: when the replication group exists
      type: list
      elements: str
      sample: [app-cache-001]
"""

import re
from time import monotonic
from time import sleep

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule.

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.modules import AnsibleAWSModule
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

GROUP_PROPERTIES = {
    "description": ("ReplicationGroupDescription", "Description"),
    "node_type": ("CacheNodeType", "CacheNodeType"),
    "automatic_failover_enabled": ("AutomaticFailoverEnabled", "AutomaticFailover"),
    "multi_az_enabled": ("MultiAZEnabled", "MultiAZ"),
    "transit_encryption_enabled": ("TransitEncryptionEnabled", "TransitEncryptionEnabled"),
    "transit_encryption_mode": ("TransitEncryptionMode", "TransitEncryptionMode"),
    "snapshot_retention_limit": ("SnapshotRetentionLimit", "SnapshotRetentionLimit"),
    "snapshot_window": ("SnapshotWindow", "SnapshotWindow"),
}
MEMBER_PROPERTIES = {
    "engine_version": "EngineVersion",
    "cache_parameter_group_name": "CacheParameterGroupName",
    "cache_security_groups": "CacheSecurityGroupNames",
    "security_group_ids": "SecurityGroupIds",
    "preferred_maintenance_window": "PreferredMaintenanceWindow",
}
CREATE_ONLY_PROPERTIES = {
    "engine": "Engine",
    "num_cache_clusters": "NumCacheClusters",
    "num_node_groups": "NumNodeGroups",
    "replicas_per_node_group": "ReplicasPerNodeGroup",
    "cluster_mode": "ClusterMode",
    "cache_subnet_group_name": "CacheSubnetGroupName",
    "port": "Port",
    "at_rest_encryption_enabled": "AtRestEncryptionEnabled",
    "auth_token": "AuthToken",
}


class ReplicationGroupManager:
    BUSY_STATUSES = ("creating", "modifying", "snapshotting")

    def __init__(self, module):
        self.module = module
        self.params = module.params
        self.group_id = self.params["replication_group_id"].lower()
        if (
            not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", self.group_id)
            or self.group_id.endswith("-")
            or "--" in self.group_id
        ):
            module.fail_json(
                msg=(
                    "replication_group_id must start with a letter and contain 1 to 40 letters, digits, "
                    "or hyphens. Consecutive and trailing hyphens are invalid."
                )
            )
        if self.params["wait_timeout"] <= 0:
            module.fail_json(msg="wait_timeout must be greater than zero.")
        self.wait = self.params["wait"] and not module.check_mode
        self.client = module.client("elasticache")
        self.group = self.describe()

    def describe(self):
        try:
            groups = self.client.describe_replication_groups(ReplicationGroupId=self.group_id)["ReplicationGroups"]
        except is_boto3_error_code("ReplicationGroupNotFoundFault"):
            return {}
        return next(iter(groups), {})

    def wait_for(self, desired_status):
        deadline = monotonic() + self.params["wait_timeout"]
        while True:
            self.group = self.describe()
            status = self.group.get("Status", "absent")
            if status == desired_status:
                return
            if desired_status == "available" and status in ("create-failed", "deleting"):
                self.module.fail_json(msg=f"Replication group {self.group_id} entered status {status} while waiting.")
            remaining = deadline - monotonic()
            if remaining <= 0:
                self.module.fail_json(
                    msg=(
                        f"Timed out waiting for replication group {self.group_id} to become {desired_status}. "
                        f"Last status was {status}."
                    )
                )
            sleep(min(15, remaining))

    def ensure_present(self):
        status = self.group.get("Status")
        if status == "deleting":
            if not self.wait and not self.module.check_mode:
                self.module.fail_json(msg=f"Replication group {self.group_id} is deleting. Retry after deletion.")
            if self.wait:
                self.wait_for("absent")
            return self.create()
        if not self.group:
            return self.create()
        if status in self.BUSY_STATUSES:
            if not self.wait:
                return False
            self.wait_for("available")
        if self.group.get("Status") != "available":
            self.module.fail_json(
                msg=f"Cannot modify replication group {self.group_id} in status {self.group.get('Status')}."
            )
        return self.modify()

    def create(self):
        missing = [option for option in ("description", "node_type") if not self.params[option]]
        if missing:
            self.module.fail_json(msg=f"Creating a replication group requires {', '.join(missing)}.")
        if self.params["auth_token"] is not None and not self.params["transit_encryption_enabled"]:
            self.module.fail_json(
                msg="auth_token requires transit_encryption_enabled when creating a replication group."
            )
        if self.module.check_mode:
            return True

        options = {
            **CREATE_ONLY_PROPERTIES,
            **MEMBER_PROPERTIES,
            **{option: request for option, (request, _response) in GROUP_PROPERTIES.items()},
        }
        request = {key: self.params[option] for option, key in options.items() if self.params[option] is not None}
        if self.params["tags"]:
            request["Tags"] = ansible_dict_to_boto3_tag_list(self.params["tags"])
        self.group = self.client.create_replication_group(ReplicationGroupId=self.group_id, **request)[
            "ReplicationGroup"
        ]
        if self.wait:
            self.wait_for("available")
        return True

    def member_changes(self):
        desired = {option: self.params[option] for option in MEMBER_PROPERTIES if self.params[option] is not None}
        if not desired:
            return {}

        clusters = self.group.get("MemberClusters", [])
        if not clusters:
            self.module.fail_json(msg=f"Replication group {self.group_id} has no member clusters to compare.")
        member = self.client.describe_cache_clusters(CacheClusterId=clusters[0])["CacheClusters"][0]
        pending = member.get("PendingModifiedValues", {})
        current_version = pending.get("EngineVersion", member.get("EngineVersion", ""))
        changes = {}
        if "engine_version" in desired:
            version = desired["engine_version"]
            if current_version != version and not current_version.startswith(f"{version}."):
                changes["EngineVersion"] = version
        if "cache_parameter_group_name" in desired:
            current = member.get("CacheParameterGroup", {}).get("CacheParameterGroupName")
            if current != desired["cache_parameter_group_name"]:
                changes["CacheParameterGroupName"] = desired["cache_parameter_group_name"]
        if "preferred_maintenance_window" in desired:
            window = desired["preferred_maintenance_window"]
            if member.get("PreferredMaintenanceWindow", "").lower() != window.lower():
                changes["PreferredMaintenanceWindow"] = window
        for option, list_key, id_key in (
            ("cache_security_groups", "CacheSecurityGroups", "CacheSecurityGroupName"),
            ("security_group_ids", "SecurityGroups", "SecurityGroupId"),
        ):
            if option in desired and set(desired[option]) != {group[id_key] for group in member.get(list_key, [])}:
                changes[MEMBER_PROPERTIES[option]] = desired[option]
        return changes

    def update_tags(self):
        desired = self.params["tags"]
        if desired is None:
            return False

        arn = self.group["ARN"]
        current = boto3_tag_list_to_ansible_dict(
            self.client.list_tags_for_resource(ResourceName=arn).get("TagList", [])
        )
        to_add, to_remove = compare_aws_tags(current, desired, purge_tags=self.params["purge_tags"])
        if not self.module.check_mode:
            if to_remove:
                self.client.remove_tags_from_resource(ResourceName=arn, TagKeys=to_remove)
            if to_add:
                self.client.add_tags_to_resource(ResourceName=arn, Tags=ansible_dict_to_boto3_tag_list(to_add))
        return bool(to_add or to_remove)

    def modify(self):
        current = dict(self.group)
        for option in ("AutomaticFailover", "MultiAZ"):
            current[option] = current.get(option) in ("enabled", "enabling")
        current["TransitEncryptionEnabled"] = current.get("TransitEncryptionEnabled", False)
        changes = {
            request: self.params[option]
            for option, (request, response) in GROUP_PROPERTIES.items()
            if self.params[option] is not None and current.get(response) != self.params[option]
        }
        if "TransitEncryptionEnabled" in changes:
            if not changes["TransitEncryptionEnabled"] or self.params["transit_encryption_mode"] != "preferred":
                self.module.fail_json(
                    msg="Existing replication groups only support enabling transit encryption in preferred mode."
                )
            changes["TransitEncryptionMode"] = "preferred"
        if (
            changes.get("SnapshotRetentionLimit", 0) > 0
            and not current.get("SnapshotRetentionLimit")
            and not current.get("ClusterEnabled")
        ):
            source = current.get("SnapshottingClusterId") or next(
                (
                    member["CacheClusterId"]
                    for group in current.get("NodeGroups", [])
                    for member in group.get("NodeGroupMembers", [])
                    if member.get("CurrentRole") == "primary"
                ),
                None,
            )
            if source:
                changes["SnapshottingClusterId"] = source
        changes.update(self.member_changes())
        tags_changed = self.update_tags()
        if changes and not self.module.check_mode:
            if tags_changed:
                self.wait_for("available")
            self.group = self.client.modify_replication_group(
                ReplicationGroupId=self.group_id, ApplyImmediately=True, **changes
            )["ReplicationGroup"]
            if self.wait:
                self.wait_for("available")
        return bool(changes) or tags_changed

    def ensure_absent(self):
        status = self.group.get("Status")
        if not status:
            return False
        if status == "deleting":
            if self.wait:
                self.wait_for("absent")
            return False
        if self.module.check_mode:
            return True
        if status in self.BUSY_STATUSES:
            if not self.wait:
                self.module.fail_json(msg=f"Replication group {self.group_id} is {status}. Retry when available.")
            self.wait_for("available")

        request = {}
        if self.params["retain_primary_cluster"] is not None:
            request["RetainPrimaryCluster"] = self.params["retain_primary_cluster"]
        try:
            self.group = self.client.delete_replication_group(ReplicationGroupId=self.group_id, **request)[
                "ReplicationGroup"
            ]
        except is_boto3_error_code("ReplicationGroupNotFoundFault"):
            self.group = {}
            return False
        if self.wait:
            self.wait_for("absent")
        return True


def main():
    module = AnsibleAWSModule(
        argument_spec=dict(
            replication_group_id=dict(type="str", required=True, aliases=["name"]),
            state=dict(type="str", choices=["present", "absent"], default="present"),
            description=dict(type="str"),
            engine=dict(type="str", choices=["redis", "valkey"], default="redis"),
            engine_version=dict(type="str"),
            node_type=dict(type="str"),
            num_cache_clusters=dict(type="int"),
            num_node_groups=dict(type="int"),
            replicas_per_node_group=dict(type="int"),
            cluster_mode=dict(type="str", choices=["enabled", "disabled"]),
            automatic_failover_enabled=dict(type="bool"),
            multi_az_enabled=dict(type="bool"),
            transit_encryption_enabled=dict(type="bool"),
            transit_encryption_mode=dict(type="str", choices=["preferred", "required"]),
            at_rest_encryption_enabled=dict(type="bool"),
            auth_token=dict(type="str", no_log=True),
            cache_parameter_group_name=dict(type="str"),
            cache_subnet_group_name=dict(type="str"),
            cache_security_groups=dict(type="list", elements="str"),
            security_group_ids=dict(type="list", elements="str"),
            port=dict(type="int"),
            snapshot_retention_limit=dict(type="int"),
            snapshot_window=dict(type="str"),
            preferred_maintenance_window=dict(type="str"),
            tags=dict(type="dict", aliases=["resource_tags"]),
            purge_tags=dict(type="bool", default=True),
            retain_primary_cluster=dict(type="bool"),
            wait=dict(type="bool", default=True),
            wait_timeout=dict(type="int", default=1200),
        ),
        mutually_exclusive=[
            ("num_cache_clusters", "num_node_groups"),
            ("num_cache_clusters", "replicas_per_node_group"),
            ("cache_subnet_group_name", "cache_security_groups"),
            ("security_group_ids", "cache_security_groups"),
        ],
        supports_check_mode=True,
    )
    try:
        manager = ReplicationGroupManager(module)
        changed = manager.ensure_present() if module.params["state"] == "present" else manager.ensure_absent()
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to manage ElastiCache replication group")

    module.exit_json(changed=changed, replication_group=camel_dict_to_snake_dict(manager.group))


if __name__ == "__main__":
    main()
