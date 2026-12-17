#!/usr/bin/python

# Copyright (c) 2017 Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: eks_cluster
version_added: 1.0.0
short_description: Manage Amazon EKS clusters
description:
  - Creates and deletes Amazon Elastic Kubernetes Service (EKS) clusters, and updates their Kubernetes version
    and tags.
  - O(role_arn), O(subnets) and O(security_groups) of an existing cluster cannot be changed by this module.
    Changing them fails.
  - The Kubernetes version can only be upgraded, and EKS only upgrades one minor version at a time.
  - Before it deletes a cluster that is being created or updated, the module always waits for the cluster to
    become active, whatever O(wait) is set to.
  - Prior to release 5.0.0 this module was called M(community.aws.aws_eks_cluster). The usage did not change.
author:
  - Will Thames (@willthames)
options:
  cluster_name:
    description:
      - Name of the EKS cluster.
      - Prior to release 13.0.0 this option was called O(name), which is kept as an alias.
    required: true
    type: str
    aliases: ["name"]
  version:
    description:
      - The Kubernetes version of the cluster, for example V(1.33).
      - When not set, EKS creates the cluster with its default version, and the version of an existing
        cluster is not changed.
      - A higher version than the one of an existing cluster upgrades the cluster. A lower version fails.
      - Quote the version. YAML reads an unquoted V(1.30) as the number V(1.3).
    type: str
  role_arn:
    description:
      - ARN of the IAM role that gives EKS permission to manage AWS resources for the cluster.
      - Required when O(state=present).
    type: str
  subnets:
    description:
      - IDs of the subnets for the network interfaces of the cluster.
      - EKS needs at least two subnets in different Availability Zones.
      - Required when O(state=present).
    type: list
    elements: str
  security_groups:
    description:
      - Names or IDs of the security groups for the network interfaces of the cluster.
      - EKS always creates a cluster security group too. These security groups are added to it.
      - Names are looked up in the VPC of the first of O(subnets).
      - When not set, the security groups of an existing cluster are not compared.
    type: list
    elements: str
  state:
    description:
      - Whether the EKS cluster should exist or not.
    choices:
      - absent
      - present
    default: present
    type: str
  wait:
    description:
      - Whether to wait until the cluster is active after it is created, gone after it is deleted, or
        upgraded after its version is changed.
      - When V(true) and the cluster is being created or updated, also waits for it to become active before
        comparing it with the task.
    type: bool
    default: false
  wait_timeout:
    description:
      - How long to wait for the cluster, in seconds.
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
  - Requires the IAM permissions C(eks:CreateCluster), C(eks:DeleteCluster), C(eks:DescribeCluster),
    C(eks:DescribeUpdate), C(eks:UpdateClusterVersion), C(eks:TagResource), C(eks:UntagResource), and
    C(iam:PassRole) on O(role_arn).
  - Also requires C(ec2:DescribeSubnets) and C(ec2:DescribeSecurityGroups) when O(security_groups) holds names.
seealso:
  - module: community.aws.eks_cluster_info
  - module: community.aws.eks_fargate_profile
  - module: community.aws.eks_nodegroup
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Create an EKS cluster and wait for it to be active
  community.aws.eks_cluster:
    cluster_name: "my-cluster"
    version: "1.35"
    role_arn: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    subnets:
      - "subnet-aaaa1111"
      - "subnet-bbbb2222"
    security_groups:
      - "my-eks-sg"
      - "sg-abcd1234"
    tags:
      env: "test"
    wait: true
  register: my_cluster

- name: Create an EKS cluster with only the cluster security group that EKS creates
  community.aws.eks_cluster:
    cluster_name: "my-cluster"
    role_arn: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    subnets:
      - "subnet-aaaa1111"
      - "subnet-bbbb2222"

- name: Upgrade the Kubernetes version of an EKS cluster and wait for the upgrade to finish
  community.aws.eks_cluster:
    cluster_name: "my-cluster"
    version: "1.36"
    role_arn: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    subnets:
      - "subnet-aaaa1111"
      - "subnet-bbbb2222"
    wait: true
    wait_timeout: 3600

- name: Add a tag to an EKS cluster and keep its other tags
  community.aws.eks_cluster:
    cluster_name: "my-cluster"
    role_arn: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    subnets:
      - "subnet-aaaa1111"
      - "subnet-bbbb2222"
    tags:
      owner: "platform-team"
    purge_tags: false

- name: Delete an EKS cluster and wait for it to be gone
  community.aws.eks_cluster:
    cluster_name: "my-cluster"
    state: absent
    wait: true
"""

RETURN = r"""
cluster:
  description:
    - The EKS cluster.
    - Empty when O(state=absent), and in check mode when the cluster would have been created.
    - Prior to release 13.0.0 the fields of the cluster were returned at the top level of the result.
  returned: always
  type: dict
  contains:
    name:
      description: The name of the cluster.
      returned: when the cluster exists
      type: str
      sample: "my-cluster"
    arn:
      description: The ARN of the cluster.
      returned: when the cluster exists
      type: str
      sample: "arn:aws:eks:us-east-1:123456789012:cluster/my-cluster"
    id:
      description: The ID of a local cluster on an AWS Outpost.
      returned: when the cluster exists and AWS reports it
      type: str
      sample: "a1b2c3d4-5678-90ab-cdef-EXAMPLE11111"
    created_at:
      description: The date and time the cluster was created.
      returned: when the cluster exists
      type: str
      sample: "2024-06-06T11:56:56.242000+00:00"
    version:
      description: The Kubernetes version of the cluster.
      returned: when the cluster exists
      type: str
      sample: "1.32"
    platform_version:
      description: The EKS platform version of the cluster.
      returned: when the cluster exists and AWS reports it
      type: str
      sample: "eks.5"
    endpoint:
      description: The endpoint of the Kubernetes API server.
      returned: when the cluster exists and AWS reports it, usually once the cluster is active
      type: str
      sample: "https://A1B2C3D4E5F6.gr7.us-east-1.eks.amazonaws.com"
    role_arn:
      description: The ARN of the IAM role of the cluster.
      returned: when the cluster exists
      type: str
      sample: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    status:
      description:
        - The status of the cluster.
        - One of V(CREATING), V(ACTIVE), V(UPDATING), V(DELETING), V(FAILED) or V(PENDING).
      returned: when the cluster exists
      type: str
      sample: "ACTIVE"
    client_request_token:
      description: The idempotency token used when the cluster was created.
      returned: when the cluster exists and AWS reports it
      type: str
      sample: "a1b2c3d4-5678-90ab-cdef-EXAMPLE22222"
    deletion_protection:
      description: Whether the cluster is protected against deletion.
      returned: when the cluster exists and AWS reports it
      type: bool
      sample: false
    tags:
      description: The tags of the cluster. The keys are returned as they are.
      returned: when the cluster exists
      type: dict
      sample: {"env": "test", "CostCenter": "1234"}
    resources_vpc_config:
      description: The VPC configuration of the cluster.
      returned: when the cluster exists
      type: dict
      contains:
        subnet_ids:
          description: The IDs of the subnets of the cluster.
          returned: always
          type: list
          elements: str
          sample: ["subnet-aaaa1111", "subnet-bbbb2222"]
        security_group_ids:
          description: The IDs of the security groups given when the cluster was created.
          returned: always
          type: list
          elements: str
          sample: ["sg-abcd1234"]
        cluster_security_group_id:
          description: The ID of the cluster security group that EKS created.
          returned: when AWS reports it
          type: str
          sample: "sg-0123456789abcdef0"
        vpc_id:
          description: The ID of the VPC of the cluster.
          returned: always
          type: str
          sample: "vpc-a1b2c3d4"
        endpoint_public_access:
          description: Whether the Kubernetes API server endpoint is public.
          returned: when AWS reports it
          type: bool
          sample: true
        endpoint_private_access:
          description: Whether the Kubernetes API server endpoint is reachable from inside the VPC.
          returned: when AWS reports it
          type: bool
          sample: false
        public_access_cidrs:
          description: The CIDR blocks that can reach the public endpoint.
          returned: when AWS reports it
          type: list
          elements: str
          sample: ["0.0.0.0/0"]
        control_plane_egress_mode:
          description:
            - How the control plane reaches the internet.
            - One of V(AWS_MANAGED), V(CUSTOMER_ROUTED) or V(CUSTOMER_ISOLATED).
          returned: when AWS reports it
          type: str
          sample: "AWS_MANAGED"
    kubernetes_network_config:
      description: The Kubernetes network configuration of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        service_ipv4_cidr:
          description: The CIDR block that Kubernetes service IPv4 addresses come from.
          returned: when AWS reports it
          type: str
          sample: "10.100.0.0/16"
        service_ipv6_cidr:
          description: The CIDR block that Kubernetes service IPv6 addresses come from.
          returned: when AWS reports it
          type: str
          sample: "fd00:ec2::/108"
        ip_family:
          description: The IP family of pod and service addresses, V(ipv4) or V(ipv6).
          returned: when AWS reports it
          type: str
          sample: "ipv4"
        elastic_load_balancing:
          description: The load balancing configuration of EKS Auto Mode.
          returned: when AWS reports it
          type: dict
          contains:
            enabled:
              description: Whether EKS Auto Mode manages load balancers.
              returned: when AWS reports it
              type: bool
              sample: false
            gateway_api:
              description: The Gateway API configuration.
              returned: when AWS reports it
              type: dict
              contains:
                crds:
                  description: The Gateway API custom resource definitions.
                  returned: when AWS reports it
                  type: dict
                  contains:
                    managed:
                      description: Whether EKS manages the Gateway API custom resource definitions.
                      returned: when AWS reports it
                      type: bool
                      sample: false
    logging:
      description: The control plane logging configuration of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        cluster_logging:
          description: The log types and whether they are enabled.
          returned: always
          type: list
          elements: dict
          contains:
            types:
              description:
                - The log types.
                - Any of V(api), V(audit), V(authenticator), V(controllerManager) or V(scheduler).
              returned: always
              type: list
              elements: str
              sample: ["api", "audit"]
            enabled:
              description: Whether the log types are enabled.
              returned: always
              type: bool
              sample: true
    identity:
      description: The identity provider information of the cluster.
      returned: when the cluster exists and AWS reports it, usually once the cluster is active
      type: dict
      contains:
        oidc:
          description: The OpenID Connect identity provider of the cluster.
          returned: when AWS reports it
          type: dict
          contains:
            issuer:
              description: The issuer URL of the OpenID Connect identity provider.
              returned: when AWS reports it
              type: str
              sample: "https://oidc.eks.us-east-1.amazonaws.com/id/A1B2C3D4E5F6"
    certificate_authority:
      description: The certificate authority of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        data:
          description: The Base64 encoded certificate data of the cluster, usually set once the cluster is active.
          returned: when AWS reports it
          type: str
          sample: "LS0tLS1CRUdJTiBDRVJUSUZJQ0FURS0tLS0tCk1JSUM="
        active:
          description: The active certificate authority of the cluster.
          returned: when AWS reports it
          type: dict
          contains:
            id:
              description: The ID of the certificate authority.
              returned: when AWS reports it
              type: str
              sample: "a1b2c3d4"
            activated_by:
              description: Who activated the certificate authority, V(EKS) or V(CUSTOMER).
              returned: when AWS reports it
              type: str
              sample: "EKS"
    encryption_config:
      description: The encryption configuration of the cluster.
      returned: when the cluster exists and AWS reports it
      type: list
      elements: dict
      contains:
        resources:
          description: The Kubernetes resources that are encrypted.
          returned: always
          type: list
          elements: str
          sample: ["secrets"]
        provider:
          description: The key that encrypts the resources.
          returned: always
          type: dict
          contains:
            key_arn:
              description: The ARN of the KMS key.
              returned: always
              type: str
              sample: "arn:aws:kms:us-east-1:123456789012:key/a1b2c3d4-5678-90ab-cdef-EXAMPLE33333"
    connector_config:
      description: The configuration of a cluster registered with the EKS Connector.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        activation_id:
          description: The activation ID of the connector.
          returned: when AWS reports it
          type: str
          sample: "a1b2c3d4-5678-90ab-cdef-EXAMPLE44444"
        activation_code:
          description: The activation code of the connector.
          returned: when AWS reports it
          type: str
          sample: "a1b2c3d4EXAMPLE"
        activation_expiry:
          description: When the activation code expires.
          returned: when AWS reports it
          type: str
          sample: "2024-06-09T11:56:56.242000+00:00"
        provider:
          description: The provider of the cluster.
          returned: when AWS reports it
          type: str
          sample: "OTHER"
        role_arn:
          description: The ARN of the IAM role of the connector.
          returned: when AWS reports it
          type: str
          sample: "arn:aws:iam::123456789012:role/my-eks-connector-role"
    health:
      description: The health of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        issues:
          description: The issues of the cluster, empty when it is healthy.
          returned: always
          type: list
          elements: dict
          contains:
            code:
              description: The issue code.
              returned: always
              type: str
              sample: "IamRoleNotFound"
            message:
              description: A description of the issue.
              returned: always
              type: str
              sample: "The cluster role was not found."
            resource_ids:
              description: The AWS resources affected by the issue.
              returned: always
              type: list
              elements: str
              sample: ["arn:aws:iam::123456789012:role/my-eks-cluster-role"]
      sample: {"issues": []}
    outpost_config:
      description: The configuration of a local cluster on an AWS Outpost.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        outpost_arns:
          description: The ARNs of the Outposts of the cluster.
          returned: when AWS reports it
          type: list
          elements: str
          sample: ["arn:aws:outposts:us-east-1:123456789012:outpost/op-0123456789abcdef0"]
        control_plane_instance_type:
          description: The EC2 instance type of the control plane instances.
          returned: when AWS reports it
          type: str
          sample: "m5.large"
        control_plane_placement:
          description: The placement of the control plane instances.
          returned: when AWS reports it
          type: dict
          contains:
            group_name:
              description: The name of the placement group.
              returned: when AWS reports it
              type: str
              sample: "my-placement-group"
            spread_level:
              description: The spread level of the placement group, V(host) or V(rack).
              returned: when AWS reports it
              type: str
              sample: "rack"
        etcd_instance_type:
          description: The EC2 instance type of the etcd instances.
          returned: when AWS reports it
          type: str
          sample: "m5.large"
        etcd_placement:
          description: The placement of the etcd instances.
          returned: when AWS reports it
          type: dict
          contains:
            spread_level:
              description: The spread level of the etcd instances, V(host) or V(rack).
              returned: when AWS reports it
              type: str
              sample: "rack"
    access_config:
      description: The access configuration of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        bootstrap_cluster_creator_admin_permissions:
          description: Whether the IAM principal that created the cluster was given cluster admin permissions.
          returned: when AWS reports it
          type: bool
          sample: true
        authentication_mode:
          description:
            - How IAM principals are authenticated.
            - One of V(API), V(API_AND_CONFIG_MAP) or V(CONFIG_MAP).
          returned: when AWS reports it
          type: str
          sample: "API_AND_CONFIG_MAP"
    upgrade_policy:
      description: The support policy of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        support_type:
          description: The support type, V(STANDARD) or V(EXTENDED).
          returned: when AWS reports it
          type: str
          sample: "EXTENDED"
    zonal_shift_config:
      description: The zonal shift configuration of the cluster.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        enabled:
          description: Whether zonal shift is enabled.
          returned: when AWS reports it
          type: bool
          sample: false
    remote_network_config:
      description: The networks of hybrid nodes and pods outside AWS.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        remote_node_networks:
          description: The networks of the hybrid nodes.
          returned: when AWS reports it
          type: list
          elements: dict
          contains:
            cidrs:
              description: The CIDR blocks of the network.
              returned: when AWS reports it
              type: list
              elements: str
              sample: ["10.2.0.0/16"]
        remote_pod_networks:
          description: The networks of the pods on the hybrid nodes.
          returned: when AWS reports it
          type: list
          elements: dict
          contains:
            cidrs:
              description: The CIDR blocks of the network.
              returned: when AWS reports it
              type: list
              elements: str
              sample: ["10.3.0.0/16"]
    compute_config:
      description: The compute configuration of EKS Auto Mode.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        enabled:
          description: Whether EKS Auto Mode manages compute.
          returned: when AWS reports it
          type: bool
          sample: false
        node_pools:
          description: The built-in node pools.
          returned: when AWS reports it
          type: list
          elements: str
          sample: ["general-purpose", "system"]
        node_role_arn:
          description: The ARN of the IAM role of the nodes.
          returned: when AWS reports it
          type: str
          sample: "arn:aws:iam::123456789012:role/my-eks-node-role"
    storage_config:
      description: The storage configuration of EKS Auto Mode.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        block_storage:
          description: The block storage configuration.
          returned: when AWS reports it
          type: dict
          contains:
            enabled:
              description: Whether EKS Auto Mode manages block storage.
              returned: when AWS reports it
              type: bool
              sample: false
    control_plane_scaling_config:
      description: The scaling configuration of the control plane.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        tier:
          description:
            - The capacity tier of the control plane.
            - One of V(standard), V(tier-xl), V(tier-2xl), V(tier-4xl) or V(tier-8xl).
          returned: when AWS reports it
          type: str
          sample: "standard"
    kube_api_server_config:
      description: The configuration of the Kubernetes API server.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        event_ttl:
          description: How long Kubernetes events are kept.
          returned: when AWS reports it
          type: str
          sample: "1h0m0s"
        service_node_port_range:
          description: The port range of NodePort services.
          returned: when AWS reports it
          type: dict
          contains:
            min_port:
              description: The lowest port.
              returned: when AWS reports it
              type: int
              sample: 30000
            max_port:
              description: The highest port.
              returned: when AWS reports it
              type: int
              sample: 32767
    kube_scheduler_config:
      description: The configuration of the Kubernetes scheduler.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        node_resources_fit:
          description: The configuration of the NodeResourcesFit plugin.
          returned: when AWS reports it
          type: dict
          contains:
            scoring_strategy:
              description: How nodes are scored.
              returned: when AWS reports it
              type: dict
              contains:
                type:
                  description: The scoring strategy, V(LeastAllocated) or V(MostAllocated).
                  returned: when AWS reports it
                  type: str
                  sample: "LeastAllocated"
                resources:
                  description: The resources that are scored, with their weights.
                  returned: when AWS reports it
                  type: list
                  elements: dict
                  contains:
                    name:
                      description: The name of the resource.
                      returned: when AWS reports it
                      type: str
                      sample: "cpu"
                    weight:
                      description: The weight of the resource.
                      returned: when AWS reports it
                      type: int
                      sample: 1
    kube_controller_manager_config:
      description: The configuration of the Kubernetes controller manager.
      returned: when the cluster exists and AWS reports it
      type: dict
      contains:
        pod_gc_controller_config:
          description: The configuration of the pod garbage collector.
          returned: when AWS reports it
          type: dict
          contains:
            terminated_pod_gc_threshold:
              description: How many terminated pods are kept before they are deleted.
              returned: when AWS reports it
              type: int
              sample: 12500
        horizontal_pod_autoscaler_controller_config:
          description: The configuration of the horizontal pod autoscaler.
          returned: when AWS reports it
          type: dict
          contains:
            horizontal_pod_autoscaler_sync_period:
              description: How often the horizontal pod autoscaler runs.
              returned: when AWS reports it
              type: str
              sample: "15s"
"""

import uuid
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
    from botocore.exceptions import WaiterError
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict
from ansible.module_utils.common.dict_transformations import snake_dict_to_camel_dict

from ansible_collections.amazon.aws.plugins.module_utils.ec2 import describe_security_groups
from ansible_collections.amazon.aws.plugins.module_utils.ec2 import describe_subnets
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters
from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

from ansible_collections.community.aws.plugins.module_utils.eks import create_cluster
from ansible_collections.community.aws.plugins.module_utils.eks import delete_cluster
from ansible_collections.community.aws.plugins.module_utils.eks import describe_cluster
from ansible_collections.community.aws.plugins.module_utils.eks import ensure_eks_tags
from ansible_collections.community.aws.plugins.module_utils.eks import get_eks_waiter
from ansible_collections.community.aws.plugins.module_utils.eks import update_cluster_version
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

_TRANSITIONAL_STATUSES = ("CREATING", "UPDATING", "PENDING")
# DeleteCluster raises ResourceInUseException for a busy cluster, so one being created or updated is waited for.
_BUSY_STATUSES = ("CREATING", "UPDATING")

# botocore's own cluster waiters fail on DELETING and FAILED (active) and on ACTIVE, CREATING and PENDING
# (deleted). They, and the update waiter in module_utils, poll every 30 seconds.
_ACTIVE_WAITER = "cluster_active"
_DELETED_WAITER = "cluster_deleted"
_UPDATE_WAITER = "cluster_update_complete"
_WAITER_DELAY = 30
_WAITER_TARGETS = {_ACTIVE_WAITER: "active", _DELETED_WAITER: "deleted"}


def _client(module, service: str) -> Any:
    try:
        return module.client(service)
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _describe(client, module) -> Optional[Dict[str, Any]]:
    return describe_cluster(client, module.params["cluster_name"])


def _format_cluster(cluster: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not cluster:
        return {}
    result = camel_dict_to_snake_dict(cluster, ignore_list=["tags"])
    result["tags"] = cluster.get("tags") or {}
    return result


def _health_issues(cluster: Optional[Dict[str, Any]]) -> str:
    issues = ((cluster or {}).get("health") or {}).get("issues") or []
    return "; ".join(f"{issue.get('code')}: {issue.get('message')}" for issue in issues)


def _wait_for_cluster_status(client, module, waiter_name: str, force: bool = False) -> None:
    if not force and not module.params["wait"]:
        return
    name = module.params["cluster_name"]
    waiter = client.get_waiter(waiter_name)
    config = custom_waiter_config(timeout=module.params["wait_timeout"], default_pause=_WAITER_DELAY)
    try:
        waiter.wait(name=name, WaiterConfig=config)
    except WaiterError as e:
        cluster = (e.last_response or {}).get("cluster") or {}
        msg = f"Failed waiting for EKS cluster {name} to be {_WAITER_TARGETS[waiter_name]}: {e}"
        if cluster.get("status"):
            msg += f" Status: {cluster['status']}."
        issues = _health_issues(cluster)
        if issues:
            msg += f" Health issues: {issues}."
        module.fail_json(msg=msg)


def _wait_for_cluster_update(client, module, update_id: str) -> None:
    if not module.params["wait"]:
        return
    name = module.params["cluster_name"]
    waiter = get_eks_waiter(client, _UPDATE_WAITER)
    config = custom_waiter_config(timeout=module.params["wait_timeout"], default_pause=_WAITER_DELAY)
    try:
        waiter.wait(name=name, updateId=update_id, WaiterConfig=config)
    except WaiterError as e:
        update = (e.last_response or {}).get("update") or {}
        msg = f"Failed waiting for update {update_id} of EKS cluster {name} to finish: {e}"
        if update.get("status"):
            msg += f" Status: {update['status']}."
        errors = "; ".join(
            f"{error.get('errorCode')}: {error.get('errorMessage')}" for error in update.get("errors") or []
        )
        if errors:
            msg += f" Errors: {errors}."
        module.fail_json(msg=msg)


def _cluster_status_check(client, module, cluster: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Runs right after the initial describe and returns the cluster to act on. For O(state=absent),
    _ensure_absent handles every status."""
    if not cluster or module.params["state"] == "absent":
        return cluster

    name = module.params["cluster_name"]
    status = cluster["status"]
    if status == "DELETING":
        module.fail_json(
            msg=f"EKS cluster {name} is being deleted. Wait for the deletion to finish and run the task again."
        )
    if status == "FAILED":
        issues = _health_issues(cluster)
        module.fail_json(
            msg=(
                f"EKS cluster {name} is in status FAILED"
                + (f" ({issues})" if issues else "")
                + ". Delete it and create it again."
            )
        )
    if status in _TRANSITIONAL_STATUSES and module.params["wait"]:
        _wait_for_cluster_status(client, module, _ACTIVE_WAITER)
        return _describe(client, module)
    return cluster


def _security_group_ids(module, security_groups: Optional[List[str]], subnets: List[str]) -> Optional[List[str]]:
    if security_groups is None:
        return None
    # Security group names cannot start with "sg-", so anything else is a name.
    names = [group for group in security_groups if not group.startswith("sg-")]
    if not names:
        return list(security_groups)
    if not subnets:
        module.fail_json(msg=f"Cannot look up security groups {', '.join(names)} without subnets.")

    ec2 = _client(module, "ec2")
    found_subnets = describe_subnets(ec2, SubnetIds=subnets[:1])
    if not found_subnets:
        module.fail_json(msg=f"Cannot look up security groups {', '.join(names)}: subnet {subnets[0]} was not found.")
    vpc_id = found_subnets[0]["VpcId"]
    filters = [dict(Name="vpc-id", Values=[vpc_id]), dict(Name="group-name", Values=names)]
    ids_by_name = {group["GroupName"]: group["GroupId"] for group in describe_security_groups(ec2, Filters=filters)}
    missing = [name for name in names if name not in ids_by_name]
    if missing:
        module.fail_json(msg=f"Security groups {', '.join(missing)} were not found in VPC {vpc_id}.")
    return [ids_by_name.get(group, group) for group in security_groups]


def _immutable_properties_to_update(
    params: Dict[str, Any], cluster: Dict[str, Any], security_group_ids: Optional[List[str]]
) -> List[str]:
    vpc_config = cluster.get("resourcesVpcConfig") or {}
    properties_to_update = []
    if params["role_arn"] != cluster.get("roleArn"):
        properties_to_update.append("role_arn")
    if set(params["subnets"] or []) != set(vpc_config.get("subnetIds") or []):
        properties_to_update.append("subnets")
    if security_group_ids is not None and set(security_group_ids) != set(vpc_config.get("securityGroupIds") or []):
        properties_to_update.append("security_groups")
    return properties_to_update


def _version_tuple(version: str) -> Optional[Tuple[int, ...]]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return None


def _version_to_update(module, cluster: Dict[str, Any]) -> Optional[str]:
    version = module.params["version"]
    current = cluster.get("version")
    if version is None or version == current:
        return None
    desired_tuple = _version_tuple(version)
    current_tuple = _version_tuple(current or "")
    if desired_tuple and current_tuple and desired_tuple < current_tuple:
        module.fail_json(
            msg=(
                f"Cannot downgrade the Kubernetes version of EKS cluster {module.params['cluster_name']} "
                f"from {current} to {version}."
            )
        )
    # EKS itself rejects an upgrade by more than one minor version.
    return version


def _create_params(params: Dict[str, Any], security_group_ids: Optional[List[str]]) -> Dict[str, Any]:
    create = snake_dict_to_camel_dict(
        scrub_none_parameters(dict(role_arn=params["role_arn"], version=params["version"])),
        capitalize_first=False,
    )
    vpc_config = dict(subnetIds=params["subnets"])
    if security_group_ids is not None:
        vpc_config["securityGroupIds"] = security_group_ids
    create["resourcesVpcConfig"] = vpc_config
    # Tags are left out of the conversion, so their keys are kept.
    if params["tags"]:
        create["tags"] = params["tags"]
    create["clientRequestToken"] = str(uuid.uuid4())
    return create


def _create(client, module, security_group_ids: Optional[List[str]]) -> Dict[str, Any]:
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have created EKS cluster.", cluster={})

    create_cluster(client, module.params["cluster_name"], **_create_params(module.params, security_group_ids))
    _wait_for_cluster_status(client, module, _ACTIVE_WAITER)
    return dict(changed=True, msg="EKS cluster created.", cluster=_format_cluster(_describe(client, module)))


def _update(client, module, cluster: Dict[str, Any], security_group_ids: Optional[List[str]]) -> Dict[str, Any]:
    params = module.params
    name = params["cluster_name"]
    properties_to_update = _immutable_properties_to_update(params, cluster, security_group_ids)
    if properties_to_update:
        module.fail_json(
            msg=(
                f"Cannot update {', '.join(properties_to_update)} of EKS cluster {name}. "
                "Delete the cluster and create it again instead."
            )
        )

    updates = []
    version = _version_to_update(module, cluster)
    if version:
        updates.append("Kubernetes version")
        if not module.check_mode:
            update = update_cluster_version(client, name, version, clientRequestToken=str(uuid.uuid4()))
            _wait_for_cluster_update(client, module, update["id"])

    tags_changed = ensure_eks_tags(
        client,
        cluster["arn"],
        cluster.get("tags"),
        params["tags"],
        purge_tags=params["purge_tags"],
        check_mode=module.check_mode,
    )
    if tags_changed:
        updates.append("tags")

    if not updates:
        return dict(changed=False, msg="EKS cluster is up to date.", cluster=_format_cluster(cluster))
    if module.check_mode:
        return dict(
            changed=True,
            msg=f"Check mode: would have updated the {' and '.join(updates)} of EKS cluster.",
            cluster=_format_cluster(cluster),
        )
    return dict(
        changed=True,
        msg=f"Updated the {' and '.join(updates)} of EKS cluster.",
        cluster=_format_cluster(_describe(client, module)),
    )


def _ensure_present(client, module, cluster: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    security_group_ids = _security_group_ids(module, module.params["security_groups"], module.params["subnets"])
    if cluster is None:
        return _create(client, module, security_group_ids)
    return _update(client, module, cluster, security_group_ids)


def _ensure_absent(client, module, cluster: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if cluster is None:
        return dict(changed=False, msg="EKS cluster does not exist.", cluster={})
    if cluster["status"] == "DELETING":
        _wait_for_cluster_status(client, module, _DELETED_WAITER)
        return dict(changed=False, msg="EKS cluster is already being deleted.", cluster={})
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have deleted EKS cluster.", cluster={})

    if cluster["status"] in _BUSY_STATUSES:
        _wait_for_cluster_status(client, module, _ACTIVE_WAITER, force=True)
    if not delete_cluster(client, module.params["cluster_name"]):
        return dict(changed=False, msg="EKS cluster does not exist.", cluster={})
    _wait_for_cluster_status(client, module, _DELETED_WAITER)
    return dict(changed=True, msg="EKS cluster deleted.", cluster={})


def main() -> None:
    argument_spec = dict(
        cluster_name=dict(type="str", required=True, aliases=["name"]),
        version=dict(type="str"),
        role_arn=dict(type="str"),
        subnets=dict(type="list", elements="str"),
        security_groups=dict(type="list", elements="str"),
        state=dict(type="str", choices=["absent", "present"], default="present"),
        tags=dict(type="dict", aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
        wait=dict(type="bool", default=False),
        wait_timeout=dict(type="int", default=1200),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        required_if=[["state", "present", ["role_arn", "subnets"]]],
        supports_check_mode=True,
    )

    try:
        client = _client(module, "eks")
        cluster = _cluster_status_check(client, module, _describe(client, module))
        if module.params["state"] == "absent":
            result = _ensure_absent(client, module, cluster)
        else:
            result = _ensure_present(client, module, cluster)
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
