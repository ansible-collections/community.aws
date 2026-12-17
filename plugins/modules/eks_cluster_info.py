#!/usr/bin/python

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: eks_cluster_info
version_added: 13.0.0
short_description: Get information about Amazon EKS clusters
description:
  - Retrieves information about Amazon Elastic Kubernetes Service (EKS) clusters.
  - Returns one cluster when O(cluster_name) is set, and all clusters of the region otherwise.
author:
  - Domen Dobnikar (@domendobnikar)
options:
  cluster_name:
    description:
      - Name of the EKS cluster to get information about.
      - When not set, information about all clusters of the region is returned.
    type: str
    aliases: ["name"]
attributes:
  check_mode:
    support: full
    description: Only reads information, so it runs the same in check mode.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
notes:
  - Requires the IAM permissions C(eks:DescribeCluster), and C(eks:ListClusters) when O(cluster_name) is not set.
seealso:
  - module: community.aws.eks_cluster
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Get information about an EKS cluster
  community.aws.eks_cluster_info:
    cluster_name: "my-cluster"
  register: my_cluster

- name: Show the OpenID Connect issuer URL of the cluster
  ansible.builtin.debug:
    msg: "{{ my_cluster.clusters[0].identity.oidc.issuer }}"
  when: my_cluster.clusters | length > 0

- name: Get information about all EKS clusters of the region
  community.aws.eks_cluster_info:
  register: all_clusters
"""

RETURN = r"""
clusters:
  description:
    - The EKS clusters.
    - Empty when the cluster named by O(cluster_name) does not exist.
  returned: always
  type: list
  elements: dict
  contains:
    name:
      description: The name of the cluster.
      returned: always
      type: str
      sample: "my-cluster"
    arn:
      description: The ARN of the cluster.
      returned: always
      type: str
      sample: "arn:aws:eks:us-east-1:123456789012:cluster/my-cluster"
    id:
      description: The ID of a local cluster on an AWS Outpost.
      returned: when AWS reports it
      type: str
      sample: "a1b2c3d4-5678-90ab-cdef-EXAMPLE11111"
    created_at:
      description: The date and time the cluster was created.
      returned: always
      type: str
      sample: "2024-06-06T11:56:56.242000+00:00"
    version:
      description: The Kubernetes version of the cluster.
      returned: always
      type: str
      sample: "1.32"
    platform_version:
      description: The EKS platform version of the cluster.
      returned: when AWS reports it
      type: str
      sample: "eks.5"
    endpoint:
      description: The endpoint of the Kubernetes API server.
      returned: when AWS reports it, usually once the cluster is active
      type: str
      sample: "https://A1B2C3D4E5F6.gr7.us-east-1.eks.amazonaws.com"
    role_arn:
      description: The ARN of the IAM role of the cluster.
      returned: always
      type: str
      sample: "arn:aws:iam::123456789012:role/my-eks-cluster-role"
    status:
      description:
        - The status of the cluster.
        - One of V(CREATING), V(ACTIVE), V(UPDATING), V(DELETING), V(FAILED) or V(PENDING).
      returned: always
      type: str
      sample: "ACTIVE"
    client_request_token:
      description: The idempotency token used when the cluster was created.
      returned: when AWS reports it
      type: str
      sample: "a1b2c3d4-5678-90ab-cdef-EXAMPLE22222"
    deletion_protection:
      description: Whether the cluster is protected against deletion.
      returned: when AWS reports it
      type: bool
      sample: false
    tags:
      description: The tags of the cluster. The keys are returned as they are.
      returned: always
      type: dict
      sample: {"env": "test", "CostCenter": "1234"}
    resources_vpc_config:
      description: The VPC configuration of the cluster.
      returned: always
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it, usually once the cluster is active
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
      type: dict
      contains:
        support_type:
          description: The support type, V(STANDARD) or V(EXTENDED).
          returned: when AWS reports it
          type: str
          sample: "EXTENDED"
    zonal_shift_config:
      description: The zonal shift configuration of the cluster.
      returned: when AWS reports it
      type: dict
      contains:
        enabled:
          description: Whether zonal shift is enabled.
          returned: when AWS reports it
          type: bool
          sample: false
    remote_network_config:
      description: The networks of hybrid nodes and pods outside AWS.
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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
      returned: when AWS reports it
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

from typing import Any
from typing import Dict
from typing import List
from typing import Optional

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError

from ansible_collections.community.aws.plugins.module_utils.eks import describe_cluster
from ansible_collections.community.aws.plugins.module_utils.eks import list_clusters
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


def _client(module) -> Any:
    try:
        return module.client("eks")
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _format_cluster(cluster: Dict[str, Any]) -> Dict[str, Any]:
    result = camel_dict_to_snake_dict(cluster, ignore_list=["tags"])
    result["tags"] = cluster.get("tags") or {}
    return result


def _get_clusters(client, name: Optional[str] = None) -> List[Dict[str, Any]]:
    names = [name] if name else list_clusters(client)
    # A cluster deleted between the list and the describe is skipped.
    clusters = [describe_cluster(client, cluster_name) for cluster_name in names]
    return [_format_cluster(cluster) for cluster in clusters if cluster]


def main() -> None:
    argument_spec = dict(
        cluster_name=dict(type="str", aliases=["name"]),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        client = _client(module)
        clusters = _get_clusters(client, module.params["cluster_name"])
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(changed=False, msg=f"Found {len(clusters)} EKS cluster(s).", clusters=clusters)


if __name__ == "__main__":
    main()
