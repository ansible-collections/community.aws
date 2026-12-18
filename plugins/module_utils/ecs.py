# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Optional

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.errors import AWSErrorHandler
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict

# DescribeContainerInstances accepts at most 100 container instances per call.
DESCRIBE_CONTAINER_INSTANCES_BATCH_SIZE = 100


class AnsibleEcsError(AnsibleAWSError):
    pass


class EcsErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = AnsibleEcsError

    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code(["ClusterNotFoundException", "TargetNotFoundException"])


@EcsErrorHandler.list_error_handler("describe cluster {name}", None)
@AWSRetry.jittered_backoff()
def get_cluster(client, name: str) -> Optional[Dict[str, Any]]:
    """Returns the cluster, with its tags as a dict, or None when it does not exist."""
    response = client.describe_clusters(clusters=[name], include=["TAGS"])
    unexpected = [failure for failure in response.get("failures", []) if failure.get("reason") != "MISSING"]
    if unexpected:
        raise AnsibleEcsError(message=f"Unknown problem describing cluster {name}: {unexpected}")
    clusters = response.get("clusters", [])
    if not clusters:
        return None
    cluster = clusters[0]
    cluster["tags"] = boto3_tag_list_to_ansible_dict(cluster.get("tags", []), "key", "value")
    return cluster


@EcsErrorHandler.common_error_handler("create cluster")
def create_cluster(client, **params: Any) -> Dict[str, Any]:
    return client.create_cluster(**params)["cluster"]


@EcsErrorHandler.common_error_handler("update capacity providers of cluster {name}")
@AWSRetry.jittered_backoff(catch_extra_error_codes=["UpdateInProgressException"], retries=10, delay=3)
def update_cluster_capacity_providers(
    client, name: str, capacity_providers: List[str], default_capacity_provider_strategy: List[Dict[str, Any]]
) -> Dict[str, Any]:
    return client.put_cluster_capacity_providers(
        cluster=name,
        capacityProviders=capacity_providers,
        defaultCapacityProviderStrategy=default_capacity_provider_strategy,
    )["cluster"]


@EcsErrorHandler.deletion_error_handler("delete cluster {name}")
def delete_cluster(client, name: str) -> bool:
    client.delete_cluster(cluster=name)
    return True


@EcsErrorHandler.common_error_handler("tag cluster {arn}")
@AWSRetry.jittered_backoff()
def tag_cluster(client, arn: str, tags: Dict[str, str]) -> None:
    client.tag_resource(resourceArn=arn, tags=ansible_dict_to_boto3_tag_list(tags, "key", "value"))


@EcsErrorHandler.common_error_handler("untag cluster {arn}")
@AWSRetry.jittered_backoff()
def untag_cluster(client, arn: str, tag_keys: List[str]) -> None:
    client.untag_resource(resourceArn=arn, tagKeys=tag_keys)


@EcsErrorHandler.list_error_handler("list container instances of cluster {cluster}", [])
@AWSRetry.jittered_backoff()
def list_container_instance_arns(client, cluster: str) -> List[str]:
    """Returns the ARNs of every container instance of the cluster, or [] when the cluster does not exist."""
    paginator = client.get_paginator("list_container_instances")
    return paginator.paginate(cluster=cluster).build_full_result()["containerInstanceArns"]


@EcsErrorHandler.list_error_handler("describe container instances of cluster {cluster}", [])
@AWSRetry.jittered_backoff()
def describe_container_instances(client, cluster: str, container_instances: List[str]) -> List[Dict[str, Any]]:
    """Describes up to 100 container instances (IDs or ARNs) with one call."""
    return client.describe_container_instances(cluster=cluster, containerInstances=container_instances)[
        "containerInstances"
    ]


def find_container_instance(client, cluster: str, ec2_instance_id: str) -> Optional[Dict[str, Any]]:
    """Returns the container instance running on the EC2 instance, or None.

    None is also returned when the cluster does not exist: it cannot hold the instance.
    """
    arns = list_container_instance_arns(client, cluster)
    for start in range(0, len(arns), DESCRIBE_CONTAINER_INSTANCES_BATCH_SIZE):
        batch = arns[start : start + DESCRIBE_CONTAINER_INSTANCES_BATCH_SIZE]
        for instance in describe_container_instances(client, cluster, batch):
            if instance.get("ec2InstanceId") == ec2_instance_id:
                return instance
    return None


@EcsErrorHandler.common_error_handler("update attributes of container instances in cluster {cluster}")
def update_attributes(client, cluster: str, attributes: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Creates or replaces up to 10 attributes with one call."""
    return client.put_attributes(cluster=cluster, attributes=attributes)["attributes"]


@EcsErrorHandler.deletion_error_handler("delete attributes of container instances in cluster {cluster}")
def delete_attributes(client, cluster: str, attributes: List[Dict[str, str]]) -> bool:
    """Deletes up to 10 attributes with one call. Returns False when the instance or cluster is already gone."""
    client.delete_attributes(cluster=cluster, attributes=attributes)
    return True
