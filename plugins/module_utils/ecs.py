# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Optional

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.ec2 import describe_subnets
from ansible_collections.amazon.aws.plugins.module_utils.ec2 import get_ec2_security_group_ids_from_names
from ansible_collections.amazon.aws.plugins.module_utils.errors import AWSErrorHandler
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict


class AnsibleEcsError(AnsibleAWSError):
    pass


class EcsErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = AnsibleEcsError

    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code("ClusterNotFoundException")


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


@EcsErrorHandler.common_error_handler("run task")
def run_task(client, **params: Any) -> Dict[str, Any]:
    """Returns the whole response: the started ``tasks`` and the ``failures``."""
    return client.run_task(**params)


@EcsErrorHandler.common_error_handler("start task")
def start_task(client, **params: Any) -> Dict[str, Any]:
    """Returns the whole response: the started ``tasks`` and the ``failures``."""
    return client.start_task(**params)


@EcsErrorHandler.common_error_handler("stop task {task}")
def stop_task(client, cluster: str, task: str) -> Dict[str, Any]:
    return client.stop_task(cluster=cluster, task=task)["task"]


@EcsErrorHandler.common_error_handler("describe tasks of cluster {cluster}")
@AWSRetry.jittered_backoff()
def describe_tasks(client, cluster: str, tasks: List[str]) -> Dict[str, Any]:
    """Returns the whole response: the ``tasks``, with their tags, and the ``failures``."""
    return client.describe_tasks(cluster=cluster, tasks=tasks, include=["TAGS"])


def _get_security_group_ids(ec2_client, groups: List[str], subnet_id: str) -> List[str]:
    """Resolves security group names to IDs, in the VPC of the subnet."""
    subnets = describe_subnets(ec2_client, SubnetIds=[subnet_id])
    if not subnets:
        raise AnsibleEcsError(message=f"Couldn't look up security groups: subnet {subnet_id} does not exist")
    try:
        return get_ec2_security_group_ids_from_names(groups, ec2_client, subnets[0]["VpcId"])
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError, ValueError) as e:
        raise AnsibleEcsError(message="Couldn't look up security groups", exception=e) from e


def format_network_configuration(ec2_client, network_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Converts the ``network_configuration`` module option into the ECS ``networkConfiguration`` structure.

    Keys that are missing or None are left out. Security groups may be given by ID or by name.
    """
    subnets = network_config.get("subnets")
    if subnets is None:
        raise AnsibleEcsError(message="Network configuration must include subnets")
    result = dict(subnets=subnets)

    groups = network_config.get("security_groups")
    if groups is not None:
        if any(not group.startswith("sg-") for group in groups):
            groups = _get_security_group_ids(ec2_client, groups, subnets[0])
        result["securityGroups"] = groups

    assign_public_ip = network_config.get("assign_public_ip")
    if assign_public_ip is not None:
        result["assignPublicIp"] = "ENABLED" if assign_public_ip else "DISABLED"

    return dict(awsvpcConfiguration=result)
