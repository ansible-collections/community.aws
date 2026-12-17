#!/usr/bin/python

# Copyright (c) 2022 Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: eks_nodegroup
version_added: 5.3.0
short_description: Manage Amazon EKS managed node groups
description:
  - Creates, updates, and deletes Amazon Elastic Kubernetes Service (EKS) managed node groups.
  - EKS does not allow changes to O(node_role), O(subnets), O(disk_size), O(instance_types),
    O(ami_type), O(remote_access), or O(capacity_type) after a node group is created. Changing
    these options fails; delete the node group and create it again instead.
  - When O(scaling_config), O(update_config), O(labels), or O(taints) is omitted, its existing
    value is left unchanged. To remove labels or taints, pass an empty dictionary or list.
author:
  - Tiago Jarra (@tjarra)
options:
  nodegroup_name:
    description:
      - Name of the managed node group.
      - Prior to release 13.0.0 this option was called O(name), which is kept as an alias.
    required: true
    type: str
    aliases: ["name"]
  cluster_name:
    description:
      - Name of the EKS cluster.
    required: true
    type: str
  node_role:
    description:
      - ARN of the IAM role used by the nodes in the managed node group.
      - Required when creating a node group.
    type: str
  subnets:
    description:
      - IDs of the subnets in which to launch the nodes.
      - Required when creating a node group.
    type: list
    elements: str
  scaling_config:
    description:
      - Scaling configuration for the Auto Scaling group associated with the node group.
      - On creation, specify all of O(scaling_config.min_size), O(scaling_config.max_size), and
        O(scaling_config.desired_size), or omit
        O(scaling_config) to use the Amazon EKS default.
      - On update, any of these values can be specified independently.
    type: dict
    suboptions:
      min_size:
        description: Minimum number of nodes to which the node group can scale in.
        type: int
      max_size:
        description: Maximum number of nodes to which the node group can scale out.
        type: int
      desired_size:
        description: Desired number of nodes in the node group.
        type: int
  disk_size:
    description:
      - Disk size in GiB for nodes in the node group.
      - Omit when using O(launch_template).
      - Required only when overriding the Amazon EKS default during creation.
    type: int
  instance_types:
    description:
      - Instance types for nodes in the node group.
      - Omit when using O(launch_template).
    type: list
    elements: str
  ami_type:
    description:
      - AMI type for the node group.
      - The available values depend on the Kubernetes version and architecture. For details, see
        U(https://docs.aws.amazon.com/eks/latest/userguide/eks-linux-ami-versions.html).
    type: str
    choices:
      - AL2_x86_64
      - AL2_x86_64_GPU
      - AL2_ARM_64
      - CUSTOM
      - BOTTLEROCKET_ARM_64
      - BOTTLEROCKET_x86_64
      - BOTTLEROCKET_ARM_64_FIPS
      - BOTTLEROCKET_x86_64_FIPS
      - BOTTLEROCKET_ARM_64_NVIDIA
      - BOTTLEROCKET_x86_64_NVIDIA
      - BOTTLEROCKET_ARM_64_NVIDIA_FIPS
      - BOTTLEROCKET_x86_64_NVIDIA_FIPS
      - AL2023_x86_64_STANDARD
      - AL2023_ARM_64_STANDARD
      - AL2023_x86_64_NEURON
      - AL2023_x86_64_NVIDIA
      - AL2023_ARM_64_NVIDIA
      - WINDOWS_CORE_2019_x86_64
      - WINDOWS_FULL_2019_x86_64
      - WINDOWS_CORE_2022_x86_64
      - WINDOWS_FULL_2022_x86_64
      - WINDOWS_CORE_2025_x86_64
      - WINDOWS_FULL_2025_x86_64
  remote_access:
    description:
      - Remote access (SSH) configuration for the node group.
      - O(remote_access) cannot be specified with O(launch_template).
    type: dict
    suboptions:
      ec2_ssh_key:
        description: Name of the Amazon EC2 key pair used for SSH access to the nodes.
        type: str
      source_security_groups:
        description: IDs of security groups allowed to access the nodes over SSH.
        type: list
        elements: str
        aliases: ["source_sg"]
  update_config:
    description:
      - Configuration for managed node group updates.
      - Omit to leave the existing configuration unchanged.
    type: dict
    suboptions:
      max_unavailable:
        description: Maximum number of nodes unavailable at once during a version update.
        type: int
      max_unavailable_percentage:
        description: Maximum percentage of nodes unavailable during a version update.
        type: int
  labels:
    description:
      - Kubernetes labels applied to the nodes in the node group.
      - Omit to leave existing labels unchanged, or pass an empty dictionary to remove all labels.
    type: dict
  taints:
    description:
      - Kubernetes taints applied to the nodes in the node group.
      - Omit to leave existing taints unchanged, or pass an empty list to remove all taints.
    type: list
    elements: dict
    suboptions:
      key:
        description: Key of the taint.
        type: str
        required: true
      value:
        description: Value of the taint.
        type: str
      effect:
        description: Effect of the taint.
        type: str
        required: true
        choices:
          - NO_SCHEDULE
          - NO_EXECUTE
          - PREFER_NO_SCHEDULE
  launch_template:
    description:
      - Launch template specification for the node group.
      - Specify either O(launch_template.id) or O(launch_template.name), and optionally
        O(launch_template.version).
      - O(launch_template) cannot be specified with O(disk_size), O(remote_access), or O(ami_type).
      - For an existing node group, only O(launch_template.version) can be changed.
    type: dict
    suboptions:
      name:
        description: Name of the launch template.
        type: str
      version:
        description: Launch template version to use. If omitted on creation, the default version is used.
        type: str
      id:
        description: ID of the launch template.
        type: str
  capacity_type:
    description:
      - Capacity type for the node group.
      - Omit to use the Amazon EKS default on creation or leave the existing value unchanged.
    type: str
    choices:
      - ON_DEMAND
      - SPOT
  release_version:
    description:
      - Version of the Amazon EKS optimized AMI to use when creating the node group.
      - Omit to use the Amazon EKS default.
    type: str
  state:
    description:
      - Whether the node group should exist.
    choices:
      - absent
      - present
    default: present
    type: str
  tags:
    description:
      - Dictionary of resource tags.
    type: dict
    aliases: ["resource_tags"]
  purge_tags:
    description:
      - Whether to remove existing tags that are not specified in O(tags).
    type: bool
    default: true
  wait:
    description:
      - Whether to wait until the node group is active after creation or gone after deletion.
      - Updates are always waited for before the module returns or performs another update.
    type: bool
    default: false
  wait_timeout:
    description:
      - How long to wait for the node group or its update, in seconds.
    default: 1200
    type: int
attributes:
  check_mode:
    support: full
    description: Can run in check mode and report what would change without changing the target.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
notes:
  - Requires the IAM permissions C(eks:CreateNodegroup), C(eks:DeleteNodegroup),
    C(eks:DescribeNodegroup), C(eks:DescribeUpdate), C(eks:UpdateNodegroupConfig),
    C(eks:UpdateNodegroupVersion), C(eks:TagResource), and C(eks:UntagResource).
  - Creating a node group also requires C(iam:PassRole) on O(node_role). The first node group in an
    account may require C(iam:CreateServiceLinkedRole) for the EKS node group service-linked role.
seealso:
  - module: community.aws.eks_cluster
  - module: community.aws.eks_fargate_profile
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Create an EKS managed node group
  community.aws.eks_nodegroup:
    nodegroup_name: "test-nodegroup"
    cluster_name: "test-cluster"
    node_role: "arn:aws:iam::123456789012:role/eks-nodegroup-role"
    subnets:
      - "subnet-aaaa1111"
      - "subnet-bbbb2222"
    scaling_config:
      min_size: 1
      max_size: 2
      desired_size: 1
    instance_types:
      - "t3.medium"
    ami_type: "AL2023_x86_64_STANDARD"
    wait: true

- name: Update the scaling configuration of an EKS managed node group
  community.aws.eks_nodegroup:
    nodegroup_name: "test-nodegroup"
    cluster_name: "test-cluster"
    scaling_config:
      min_size: 1
      max_size: 4
      desired_size: 2

- name: Delete an EKS managed node group
  community.aws.eks_nodegroup:
    nodegroup_name: "test-nodegroup"
    cluster_name: "test-cluster"
    state: absent
    wait: true
"""

RETURN = r"""
msg:
  description: A message describing the result of the operation.
  returned: always
  type: str
  sample: "Node group created."
nodegroup:
  description:
    - The managed node group returned by Amazon EKS.
    - Empty when O(state=absent), when the node group does not exist, and in check mode when it would be created or deleted.
  returned: always
  type: dict
  contains:
    nodegroup_name:
      description: Name of the managed node group.
      returned: when defined
      type: str
      sample: "test-nodegroup"
    nodegroup_arn:
      description: ARN of the managed node group.
      returned: when defined
      type: str
      sample: "arn:aws:eks:us-east-1:123456789012:nodegroup/test-cluster/test-nodegroup/0123456789abcdef"
    cluster_name:
      description: Name of the EKS cluster.
      returned: when defined
      type: str
      sample: "test-cluster"
    version:
      description: Kubernetes version of the managed node group.
      returned: when defined
      type: str
      sample: "1.33"
    release_version:
      description: Version of the Amazon EKS optimized AMI deployed with the node group.
      returned: when defined
      type: str
      sample: "1.33.0-20250101"
    created_at:
      description: Date and time the node group was created.
      returned: when defined
      type: str
      sample: "2025-01-18T20:00:00+00:00"
    modified_at:
      description: Date and time the node group was last modified.
      returned: when defined
      type: str
      sample: "2025-01-18T20:00:00+00:00"
    status:
      description: Current status of the node group.
      returned: when defined
      type: str
      sample: "ACTIVE"
    capacity_type:
      description: Capacity type of the node group.
      returned: when defined
      type: str
      sample: "ON_DEMAND"
    scaling_config:
      description: Scaling configuration of the node group.
      returned: when defined
      type: dict
      contains:
        min_size:
          description: Minimum number of nodes.
          returned: when defined
          type: int
          sample: 1
        max_size:
          description: Maximum number of nodes.
          returned: when defined
          type: int
          sample: 4
        desired_size:
          description: Desired number of nodes.
          returned: when defined
          type: int
          sample: 2
    instance_types:
      description: EC2 instance types used by the node group.
      returned: when defined
      type: list
      elements: str
      sample: ["t3.medium"]
    subnets:
      description: Subnet IDs used by the node group.
      returned: when defined
      type: list
      elements: str
      sample: ["subnet-aaaa1111", "subnet-bbbb2222"]
    remote_access:
      description: Remote access configuration for the node group.
      returned: when defined
      type: dict
      contains:
        ec2_ssh_key:
          description: EC2 key pair name used for SSH access.
          returned: when defined
          type: str
          sample: "eks-nodegroup-key"
        source_security_groups:
          description: Security groups allowed to access the nodes.
          returned: when defined
          type: list
          elements: str
          sample: ["sg-0123456789abcdef0"]
    ami_type:
      description: AMI type used by the node group.
      returned: when defined
      type: str
      sample: "AL2023_x86_64_STANDARD"
    node_role:
      description: ARN of the IAM role used by the nodes.
      returned: when defined
      type: str
      sample: "arn:aws:iam::123456789012:role/eks-nodegroup-role"
    labels:
      description: Kubernetes labels applied to the nodes.
      returned: when defined
      type: dict
      sample:
        environment: "test"
    taints:
      description: Kubernetes taints applied to the nodes.
      returned: when defined
      type: list
      elements: dict
      contains:
        key:
          description: Key of the taint.
          returned: when defined
          type: str
          sample: "dedicated"
        value:
          description: Value of the taint.
          returned: when defined
          type: str
          sample: "batch"
        effect:
          description: Effect of the taint.
          returned: when defined
          type: str
          sample: "NO_SCHEDULE"
    resources:
      description: AWS resources associated with the node group.
      returned: when defined
      type: dict
      contains:
        auto_scaling_groups:
          description: Auto Scaling groups associated with the node group.
          returned: when defined
          type: list
          elements: dict
          contains:
            name:
              description: Name of the Auto Scaling group.
              returned: when defined
              type: str
              sample: "eks-test-nodegroup-01234567"
        remote_access_security_group:
          description: Security group used for remote access.
          returned: when defined
          type: str
          sample: "sg-0123456789abcdef0"
    disk_size:
      description: Disk size in GiB for nodes in the node group.
      returned: when defined
      type: int
      sample: 20
    health:
      description: Health information for the node group.
      returned: when defined
      type: dict
      contains:
        issues:
          description: Health issues reported for the node group.
          returned: when defined
          type: list
          elements: dict
          contains:
            code:
              description: Code identifying the health issue.
              returned: when defined
              type: str
              sample: "NodeCreationFailure"
            message:
              description: Description of the health issue.
              returned: when defined
              type: str
              sample: "Instances failed to join the kubernetes cluster."
            resource_ids:
              description: AWS resource IDs associated with the issue.
              returned: when defined
              type: list
              elements: str
              sample: ["i-0123456789abcdef0"]
    update_config:
      description: Update configuration for the node group.
      returned: when defined
      type: dict
      contains:
        max_unavailable:
          description: Maximum number of nodes unavailable during an update.
          returned: when defined
          type: int
          sample: 1
        max_unavailable_percentage:
          description: Maximum percentage of nodes unavailable during an update.
          returned: when defined
          type: int
          sample: 25
        update_strategy:
          description: Strategy used to update the node group.
          returned: when defined
          type: str
          sample: "DEFAULT"
    launch_template:
      description: Launch template used by the node group, if any.
      returned: when defined
      type: dict
      contains:
        name:
          description: Name of the launch template.
          returned: when defined
          type: str
          sample: "eks-nodegroup-template"
        version:
          description: Version of the launch template.
          returned: when defined
          type: str
          sample: "1"
        id:
          description: ID of the launch template.
          returned: when defined
          type: str
          sample: "lt-0123456789abcdef0"
    tags:
      description: Tags associated with the node group.
      returned: when defined
      type: dict
      sample:
        environment: "test"
    node_repair_config:
      description: Node repair configuration for the node group.
      returned: when defined
      type: dict
      contains:
        enabled:
          description: Whether automatic node repair is enabled.
          returned: when defined
          type: bool
          sample: true
        max_unhealthy_node_threshold_count:
          description: Maximum unhealthy nodes before repair is paused.
          returned: when defined
          type: int
          sample: 2
        max_unhealthy_node_threshold_percentage:
          description: Maximum percentage of unhealthy nodes before repair is paused.
          returned: when defined
          type: int
          sample: 20
        max_parallel_nodes_repaired_count:
          description: Maximum number of nodes repaired in parallel.
          returned: when defined
          type: int
          sample: 1
        max_parallel_nodes_repaired_percentage:
          description: Maximum percentage of nodes repaired in parallel.
          returned: when defined
          type: int
          sample: 10
        node_repair_config_overrides:
          description: Per-condition node repair overrides.
          returned: when defined
          type: list
          elements: dict
          contains:
            node_monitoring_condition:
              description: Node monitoring condition targeted by the override.
              returned: when defined
              type: str
              sample: "Ready"
            node_unhealthy_reason:
              description: Node unhealthy reason targeted by the override.
              returned: when defined
              type: str
              sample: "KubeletNotReady"
            min_repair_wait_time_mins:
              description: Minimum time to wait before repairing a node.
              returned: when defined
              type: int
              sample: 10
            repair_action:
              description: Action to take when repairing the node.
              returned: when defined
              type: str
              sample: "Replace"
    warm_pool_config:
      description: Warm pool configuration for the node group.
      returned: when defined
      type: dict
      contains:
        enabled:
          description: Whether the warm pool is enabled.
          returned: when defined
          type: bool
          sample: true
        min_size:
          description: Minimum number of instances in the warm pool.
          returned: when defined
          type: int
          sample: 1
        max_group_prepared_capacity:
          description: Maximum prepared capacity of the warm pool.
          returned: when defined
          type: int
          sample: 3
        pool_state:
          description: State of instances in the warm pool.
          returned: when defined
          type: str
          sample: "STOPPED"
        reuse_on_scale_in:
          description: Whether instances are returned to the warm pool on scale-in.
          returned: when defined
          type: bool
          sample: false
"""

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
    from botocore.exceptions import WaiterError
except ImportError:
    pass  # Handled by AnsibleAWSModule

import uuid
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict
from ansible.module_utils.common.dict_transformations import snake_dict_to_camel_dict

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters
from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

from ansible_collections.community.aws.plugins.module_utils._eks.waiters import waiter_factory
from ansible_collections.community.aws.plugins.module_utils.eks import create_nodegroup
from ansible_collections.community.aws.plugins.module_utils.eks import delete_nodegroup
from ansible_collections.community.aws.plugins.module_utils.eks import describe_nodegroup
from ansible_collections.community.aws.plugins.module_utils.eks import ensure_eks_tags
from ansible_collections.community.aws.plugins.module_utils.eks import update_nodegroup_config
from ansible_collections.community.aws.plugins.module_utils.eks import update_nodegroup_version
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

_ACTIVE_WAITER = "nodegroup_ready"
_DELETED_WAITER = "nodegroup_deleted"
_UPDATE_WAITER = "nodegroup_update_complete"
_WAIT_TARGETS = {
    _ACTIVE_WAITER: "active",
    _DELETED_WAITER: "deleted",
    _UPDATE_WAITER: "complete",
}
_TRANSITIONAL_STATUSES = ("CREATING", "UPDATING")
_FAILED_STATUSES = ("CREATE_FAILED", "DELETE_FAILED")


def _client(module) -> Any:
    try:
        return module.client("eks")
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _describe(client, module) -> Optional[Dict[str, Any]]:
    return describe_nodegroup(client, module.params["cluster_name"], module.params["nodegroup_name"])


def _format_nodegroup(nodegroup: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not nodegroup:
        return {}
    result = camel_dict_to_snake_dict(nodegroup, ignore_list=["tags", "labels"])
    result["tags"] = nodegroup.get("tags") or {}
    result["labels"] = nodegroup.get("labels") or {}
    return result


def _health_issues(nodegroup: Optional[Dict[str, Any]]) -> str:
    issues = (nodegroup.get("health") or {}).get("issues") or []
    return "; ".join(f"{issue.get('code')}: {issue.get('message')}" for issue in issues)


def _warn_degraded(module, nodegroup: Optional[Dict[str, Any]]) -> None:
    if nodegroup and nodegroup.get("status") == "DEGRADED":
        module.warn(
            f"Node group {module.params['nodegroup_name']} is DEGRADED. "
            f"Health issues: {_health_issues(nodegroup) or 'none reported'}."
        )


def _wait_for_nodegroup_status(client, module, waiter_name: str, force: bool = False) -> None:
    if not force and not module.params["wait"]:
        return
    if waiter_name == _ACTIVE_WAITER:
        waiter = waiter_factory.get_waiter(client, waiter_name)
    else:
        waiter = client.get_waiter(waiter_name)
    config = custom_waiter_config(
        timeout=module.params["wait_timeout"],
        default_pause=waiter.config.delay,
    )
    try:
        waiter.wait(
            clusterName=module.params["cluster_name"],
            nodegroupName=module.params["nodegroup_name"],
            WaiterConfig=config,
        )
    except WaiterError as e:
        nodegroup = (e.last_response or {}).get("nodegroup") or {}
        status = nodegroup.get("status")
        msg = f"Failed waiting for node group {module.params['nodegroup_name']} to be {_WAIT_TARGETS[waiter_name]}: {e}"
        if status:
            msg += f" Status: {status}."
        issues = _health_issues(nodegroup)
        if issues:
            msg += f" Health issues: {issues}."
        module.fail_json(msg=msg)


def _wait_for_nodegroup_update(client, module, update_id: str) -> None:
    waiter = waiter_factory.get_waiter(client, _UPDATE_WAITER)
    config = custom_waiter_config(timeout=module.params["wait_timeout"], default_pause=10)
    try:
        waiter.wait(
            name=module.params["cluster_name"],
            nodegroupName=module.params["nodegroup_name"],
            updateId=update_id,
            WaiterConfig=config,
        )
    except WaiterError as e:
        update = (e.last_response or {}).get("update") or {}
        errors = update.get("errors") or []
        details = "; ".join(error.get("errorMessage", error.get("errorCode", "Unknown error")) for error in errors)
        msg = f"Failed waiting for update of node group {module.params['nodegroup_name']}: {e}"
        if update.get("status"):
            msg += f" Update status: {update['status']}."
        if details:
            msg += f" Errors: {details}."
        module.fail_json(msg=msg)


def _normalize_taint(taint: Dict[str, Any]) -> Tuple[Any, Any, Any]:
    return (
        taint.get("key"),
        taint.get("value"),
        taint.get("effect"),
    )


def _taint_updates(
    existing_taints: Optional[List[Dict[str, Any]]], desired_taints: Optional[List[Dict[str, Any]]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    existing_by_key = {taint.get("key"): taint for taint in existing_taints or []}
    desired_by_key = {taint.get("key"): taint for taint in desired_taints or []}
    taints_to_add_or_update = [
        taint
        for key, taint in desired_by_key.items()
        if _normalize_taint(existing_by_key.get(key, {})) != _normalize_taint(taint)
    ]
    taints_to_remove = [
        taint
        for key, taint in existing_by_key.items()
        if key not in desired_by_key or _normalize_taint(desired_by_key[key]) != _normalize_taint(taint)
    ]
    return taints_to_add_or_update, taints_to_remove


def _labels_update(
    existing_labels: Dict[str, str], desired_labels: Optional[Dict[str, str]]
) -> Tuple[Dict[str, str], List[str]]:
    labels_to_add_or_update = {
        key: value for key, value in (desired_labels or {}).items() if existing_labels.get(key) != value
    }
    labels_to_remove = [key for key in (existing_labels or {}) if key not in (desired_labels or {})]
    return labels_to_add_or_update, labels_to_remove


def _comparable_remote_access(remote_access: Optional[Dict[str, Any]]) -> Optional[Tuple[Any, Tuple[str, ...]]]:
    if remote_access is None:
        return None
    return (
        remote_access.get("ec2SshKey"),
        tuple(sorted(remote_access.get("sourceSecurityGroups") or [])),
    )


def _update_plan(module, nodegroup: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], bool]:
    params = module.params
    immutable_changes = []
    immutable_fields = (
        ("node_role", "nodeRole"),
        ("subnets", "subnets"),
        ("disk_size", "diskSize"),
        ("instance_types", "instanceTypes"),
        ("ami_type", "amiType"),
        ("capacity_type", "capacityType"),
        ("release_version", "releaseVersion"),
    )
    for option, api_field in immutable_fields:
        requested = params.get(option)
        current = nodegroup.get(api_field)
        if requested is None:
            continue
        if option in ("subnets", "instance_types"):
            differs = set(requested) != set(current or [])
        else:
            differs = requested != current
        if differs:
            immutable_changes.append(option)

    desired_remote_access = params.get("remote_access")
    if desired_remote_access is not None:
        desired_remote_access = snake_dict_to_camel_dict(
            scrub_none_parameters(desired_remote_access), capitalize_first=False
        )
        if _comparable_remote_access(desired_remote_access) != _comparable_remote_access(nodegroup.get("remoteAccess")):
            immutable_changes.append("remote_access")

    desired_launch_template = params.get("launch_template")
    version_update = None
    if desired_launch_template is not None:
        current_launch_template = nodegroup.get("launchTemplate")
        if current_launch_template is None:
            immutable_changes.append("launch_template")
        else:
            for key in ("id", "name"):
                requested = desired_launch_template.get(key)
                if requested is not None and requested != current_launch_template.get(key):
                    immutable_changes.append(f"launch_template.{key}")
            requested_version = desired_launch_template.get("version")
            if requested_version is not None and requested_version != current_launch_template.get("version"):
                version_update = snake_dict_to_camel_dict(
                    scrub_none_parameters(desired_launch_template), capitalize_first=False
                )
                version_update.pop("name", None)
                version_update.pop("id", None)
                version_update.update(
                    {key: current_launch_template[key] for key in ("id", "name") if current_launch_template.get(key)}
                )

    if immutable_changes:
        module.fail_json(
            msg=(
                f"Cannot modify {', '.join(immutable_changes)} of node group {params['nodegroup_name']}. "
                "Delete the node group and create it again instead."
            )
        )

    config_updates = {}
    desired_scaling = params.get("scaling_config")
    if desired_scaling is not None:
        scaling = scrub_none_parameters(snake_dict_to_camel_dict(desired_scaling, capitalize_first=False))
        current_scaling = nodegroup.get("scalingConfig") or {}
        scaling = {key: value for key, value in scaling.items() if current_scaling.get(key) != value}
        if scaling:
            config_updates["scalingConfig"] = scaling

    desired_update_config = params.get("update_config")
    if desired_update_config is not None:
        update_config = scrub_none_parameters(snake_dict_to_camel_dict(desired_update_config, capitalize_first=False))
        current_update_config = nodegroup.get("updateConfig") or {}
        update_config = {key: value for key, value in update_config.items() if current_update_config.get(key) != value}
        if update_config:
            config_updates["updateConfig"] = update_config

    desired_labels = params.get("labels")
    if desired_labels is not None:
        labels_to_add_or_update, labels_to_remove = _labels_update(nodegroup.get("labels") or {}, desired_labels)
        labels = {}
        if labels_to_add_or_update:
            labels["addOrUpdateLabels"] = labels_to_add_or_update
        if labels_to_remove:
            labels["removeLabels"] = labels_to_remove
        if labels:
            config_updates["labels"] = labels

    desired_taints = params.get("taints")
    if desired_taints is not None:
        taints_to_add_or_update, taints_to_remove = _taint_updates(nodegroup.get("taints"), desired_taints)
        taints = {}
        if taints_to_add_or_update:
            taints["addOrUpdateTaints"] = [
                scrub_none_parameters(snake_dict_to_camel_dict(taint, capitalize_first=False))
                for taint in taints_to_add_or_update
            ]
        if taints_to_remove:
            taints["removeTaints"] = taints_to_remove
        if taints:
            config_updates["taints"] = taints

    tags_changed = False
    if params.get("tags") is not None:
        tags_to_add, tags_to_remove = compare_aws_tags(
            nodegroup.get("tags") or {}, params["tags"], params["purge_tags"]
        )
        tags_changed = bool(tags_to_add or tags_to_remove)

    return config_updates, version_update, tags_changed


def _nodegroup_status_check(
    client, module, nodegroup: Optional[Dict[str, Any]], has_changes: bool
) -> Optional[Dict[str, Any]]:
    if nodegroup is None:
        return None

    status = nodegroup.get("status")
    state = module.params["state"]
    name = module.params["nodegroup_name"]
    if state == "present":
        if status == "DELETING":
            module.fail_json(
                msg=f"Node group {name} is being deleted. Wait for the deletion to finish and run the task again."
            )
        if status in _FAILED_STATUSES:
            issues = _health_issues(nodegroup)
            module.fail_json(
                msg=f"Node group {name} is in status {status}"
                + (f" ({issues})" if issues else "")
                + ". Delete it and create it again."
            )
        if status in _TRANSITIONAL_STATUSES and has_changes:
            _wait_for_nodegroup_status(client, module, _ACTIVE_WAITER, force=True)
            nodegroup = _describe(client, module)
            status = nodegroup.get("status") if nodegroup else None
            if status == "DELETING":
                module.fail_json(
                    msg=(
                        f"Node group {name} is being deleted. "
                        "Wait for the deletion to finish and run the task again."
                    )
                )
            if nodegroup and nodegroup.get("status") in _FAILED_STATUSES:
                issues = _health_issues(nodegroup)
                module.fail_json(
                    msg=f"Node group {name} is in status {nodegroup['status']}"
                    + (f" ({issues})" if issues else "")
                    + ". Delete it and create it again."
                )
    elif status in _TRANSITIONAL_STATUSES:
        _wait_for_nodegroup_status(client, module, _ACTIVE_WAITER, force=True)
        nodegroup = _describe(client, module)
    return nodegroup


def _create_params(module) -> Dict[str, Any]:
    params = module.params
    create_params = {}
    for option, api_field in (
        ("node_role", "nodeRole"),
        ("subnets", "subnets"),
        ("disk_size", "diskSize"),
        ("instance_types", "instanceTypes"),
        ("ami_type", "amiType"),
        ("capacity_type", "capacityType"),
        ("release_version", "releaseVersion"),
        ("remote_access", "remoteAccess"),
        ("scaling_config", "scalingConfig"),
        ("update_config", "updateConfig"),
    ):
        value = params.get(option)
        if value is not None:
            create_params[api_field] = (
                snake_dict_to_camel_dict(scrub_none_parameters(value), capitalize_first=False)
                if isinstance(value, dict)
                else value
            )

    if params.get("labels") is not None:
        create_params["labels"] = params["labels"]
    if params.get("taints") is not None:
        create_params["taints"] = [
            scrub_none_parameters(snake_dict_to_camel_dict(taint, capitalize_first=False)) for taint in params["taints"]
        ]
    if params.get("tags") is not None:
        create_params["tags"] = params["tags"]
    if params.get("launch_template") is not None:
        launch_template = params["launch_template"]
        if not launch_template.get("id") and not launch_template.get("name"):
            module.fail_json(msg="Specify either launch_template.id or launch_template.name.")
        if launch_template.get("id") and launch_template.get("name"):
            module.fail_json(msg="Specify only one of launch_template.id or launch_template.name.")
        create_params["launchTemplate"] = scrub_none_parameters(
            snake_dict_to_camel_dict(launch_template, capitalize_first=False)
        )
    create_params["clientRequestToken"] = str(uuid.uuid4())
    return create_params


def _create(client, module) -> Dict[str, Any]:
    params = module.params
    name = params["nodegroup_name"]
    if not params.get("node_role") or not params.get("subnets"):
        module.fail_json(msg="Options node_role and subnets are required when creating a node group.")
    if params.get("scaling_config") is not None and any(
        params["scaling_config"].get(option) is None for option in ("min_size", "max_size", "desired_size")
    ):
        module.fail_json(
            msg="When creating a node group, specify min_size, max_size, and desired_size together in scaling_config."
        )
    create_params = _create_params(module)
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have created node group.", nodegroup={})

    nodegroup = create_nodegroup(client, params["cluster_name"], name, **create_params)
    if params["wait"]:
        _wait_for_nodegroup_status(client, module, _ACTIVE_WAITER)
        nodegroup = _describe(client, module)
        _warn_degraded(module, nodegroup)
    return dict(changed=True, msg="Node group created.", nodegroup=_format_nodegroup(nodegroup))


def _update(client, module, nodegroup: Dict[str, Any]) -> Dict[str, Any]:
    params = module.params
    config_updates, version_update, tags_changed = _update_plan(module, nodegroup)
    if not config_updates and not version_update and not tags_changed:
        return dict(changed=False, msg="Node group is up to date.", nodegroup=_format_nodegroup(nodegroup))
    if module.check_mode:
        return dict(
            changed=True, msg="Check mode: would have updated node group.", nodegroup=_format_nodegroup(nodegroup)
        )

    if config_updates:
        update = update_nodegroup_config(
            client,
            params["cluster_name"],
            params["nodegroup_name"],
            **config_updates,
        )
        _wait_for_nodegroup_update(client, module, update["id"])
        nodegroup = _describe(client, module) or nodegroup

    if version_update:
        update = update_nodegroup_version(
            client,
            params["cluster_name"],
            params["nodegroup_name"],
            launchTemplate=version_update,
        )
        _wait_for_nodegroup_update(client, module, update["id"])
        nodegroup = _describe(client, module) or nodegroup

    if tags_changed:
        ensure_eks_tags(
            client,
            nodegroup["nodegroupArn"],
            nodegroup.get("tags"),
            params["tags"],
            purge_tags=params["purge_tags"],
        )
        nodegroup = _describe(client, module) or nodegroup

    return dict(changed=True, msg="Node group updated.", nodegroup=_format_nodegroup(nodegroup))


def _ensure_present(client, module, nodegroup: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if nodegroup is None:
        return _create(client, module)
    _warn_degraded(module, nodegroup)
    return _update(client, module, nodegroup)


def _ensure_absent(client, module, nodegroup: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    params = module.params
    name = params["nodegroup_name"]
    if nodegroup is None:
        return dict(changed=False, msg=f"Node group {name} does not exist.", nodegroup={})
    if nodegroup.get("status") == "DELETING":
        _wait_for_nodegroup_status(client, module, _DELETED_WAITER)
        return dict(changed=False, msg=f"Node group {name} is already being deleted.", nodegroup={})
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have deleted node group.", nodegroup={})

    deleted = delete_nodegroup(client, params["cluster_name"], name)
    if not deleted:
        return dict(changed=False, msg=f"Node group {name} does not exist.", nodegroup={})
    if params["wait"]:
        _wait_for_nodegroup_status(client, module, _DELETED_WAITER)
        msg = f"Node group {name} deleted."
    else:
        msg = f"Node group {name} deletion started."
    return dict(changed=True, msg=msg, nodegroup={})


def main() -> None:
    argument_spec = dict(
        nodegroup_name=dict(type="str", required=True, aliases=["name"]),
        cluster_name=dict(type="str", required=True),
        node_role=dict(type="str"),
        subnets=dict(type="list", elements="str"),
        scaling_config=dict(
            type="dict",
            options=dict(
                min_size=dict(type="int"),
                max_size=dict(type="int"),
                desired_size=dict(type="int"),
            ),
        ),
        disk_size=dict(type="int"),
        instance_types=dict(type="list", elements="str"),
        ami_type=dict(
            type="str",
            choices=[
                "AL2_x86_64",
                "AL2_x86_64_GPU",
                "AL2_ARM_64",
                "CUSTOM",
                "BOTTLEROCKET_ARM_64",
                "BOTTLEROCKET_x86_64",
                "BOTTLEROCKET_ARM_64_FIPS",
                "BOTTLEROCKET_x86_64_FIPS",
                "BOTTLEROCKET_ARM_64_NVIDIA",
                "BOTTLEROCKET_x86_64_NVIDIA",
                "BOTTLEROCKET_ARM_64_NVIDIA_FIPS",
                "BOTTLEROCKET_x86_64_NVIDIA_FIPS",
                "AL2023_x86_64_STANDARD",
                "AL2023_ARM_64_STANDARD",
                "AL2023_x86_64_NEURON",
                "AL2023_x86_64_NVIDIA",
                "AL2023_ARM_64_NVIDIA",
                "WINDOWS_CORE_2019_x86_64",
                "WINDOWS_FULL_2019_x86_64",
                "WINDOWS_CORE_2022_x86_64",
                "WINDOWS_FULL_2022_x86_64",
                "WINDOWS_CORE_2025_x86_64",
                "WINDOWS_FULL_2025_x86_64",
            ],
        ),
        remote_access=dict(
            type="dict",
            options=dict(
                ec2_ssh_key=dict(type="str", no_log=False),
                source_security_groups=dict(type="list", elements="str", aliases=["source_sg"]),
            ),
        ),
        update_config=dict(
            type="dict",
            options=dict(
                max_unavailable=dict(type="int"),
                max_unavailable_percentage=dict(type="int"),
            ),
        ),
        labels=dict(type="dict"),
        taints=dict(
            type="list",
            elements="dict",
            options=dict(
                key=dict(type="str", required=True, no_log=False),
                value=dict(type="str"),
                effect=dict(type="str", required=True, choices=["NO_SCHEDULE", "NO_EXECUTE", "PREFER_NO_SCHEDULE"]),
            ),
        ),
        launch_template=dict(
            type="dict",
            options=dict(
                name=dict(type="str"),
                version=dict(type="str"),
                id=dict(type="str"),
            ),
        ),
        capacity_type=dict(type="str", choices=["ON_DEMAND", "SPOT"]),
        release_version=dict(type="str"),
        tags=dict(type="dict", aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
        state=dict(type="str", choices=["absent", "present"], default="present"),
        wait=dict(type="bool", default=False),
        wait_timeout=dict(type="int", default=1200),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        mutually_exclusive=[
            ("launch_template", "instance_types"),
            ("launch_template", "disk_size"),
            ("launch_template", "remote_access"),
            ("launch_template", "ami_type"),
        ],
        supports_check_mode=True,
    )

    try:
        client = _client(module)
        nodegroup = _describe(client, module)
        nodegroup = _nodegroup_status_check(client, module, nodegroup, has_changes=False)
        if nodegroup and module.params["state"] == "present":
            config_updates, version_update, tags_changed = _update_plan(module, nodegroup)
            has_changes = bool(config_updates or version_update or tags_changed)
            if has_changes:
                nodegroup = _nodegroup_status_check(client, module, nodegroup, has_changes=True)
        else:
            has_changes = nodegroup is None and module.params["state"] == "present"
        if module.params["state"] == "absent":
            result = _ensure_absent(client, module, nodegroup)
        else:
            result = _ensure_present(client, module, nodegroup)
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
