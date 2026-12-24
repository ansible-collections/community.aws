# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_message
from ansible_collections.amazon.aws.plugins.module_utils.errors import AWSErrorHandler
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

from ansible_collections.community.aws.plugins.module_utils._ecs import waiters as _waiters

# ECS reports a missing task definition with the generic ClientException, so the message is checked too.
TASK_DEFINITION_MISSING_MESSAGE = "Unable to describe task definition"


class AnsibleEcsError(AnsibleAWSError):
    pass


class EcsErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = AnsibleEcsError

    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code("ClusterNotFoundException")


class EcsTaskDefinitionErrorHandler(EcsErrorHandler):
    @classmethod
    def _is_missing(cls) -> Callable:
        code_matches = is_boto3_error_code("ClientException")
        message_matches = is_boto3_error_message(TASK_DEFINITION_MISSING_MESSAGE)
        # Both return ClientError on a match and a fresh dummy exception class otherwise.
        if code_matches is message_matches:
            return code_matches
        return type("NeverEverRaisedException", (Exception,), {})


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


def _task_definition_with_tags(task_definition: Dict[str, Any], tags: List[Dict[str, str]]) -> Dict[str, Any]:
    task_definition["tags"] = boto3_tag_list_to_ansible_dict(tags or [], "key", "value")
    return task_definition


@EcsTaskDefinitionErrorHandler.list_error_handler("describe task definition {task_definition}", None)
@AWSRetry.jittered_backoff()
def get_task_definition(client, task_definition: str) -> Optional[Dict[str, Any]]:
    """Returns the task definition, with its tags as a dict, or None when it does not exist.

    task_definition is a family (latest ACTIVE revision), a family:revision or an ARN.
    """
    response = client.describe_task_definition(taskDefinition=task_definition, include=["TAGS"])
    return _task_definition_with_tags(response["taskDefinition"], response.get("tags"))


@EcsTaskDefinitionErrorHandler.list_error_handler("list task definitions", [])
@AWSRetry.jittered_backoff()
def list_task_definition_arns(
    client, family: Optional[str] = None, status: str = "ACTIVE", sort: str = "ASC"
) -> List[str]:
    """Returns the ARNs of the task definitions with the given status, sorted by family and revision."""
    params = dict(status=status, sort=sort)
    if family:
        params["familyPrefix"] = family
    paginator = client.get_paginator("list_task_definitions")
    return paginator.paginate(**params).build_full_result()["taskDefinitionArns"]


@EcsTaskDefinitionErrorHandler.common_error_handler("register task definition")
def register_task_definition(client, **params: Any) -> Dict[str, Any]:
    response = client.register_task_definition(**params)
    return _task_definition_with_tags(response["taskDefinition"], response.get("tags"))


@EcsTaskDefinitionErrorHandler.common_error_handler("deregister task definition {task_definition}")
def deregister_task_definition(client, task_definition: str) -> Dict[str, Any]:
    return client.deregister_task_definition(taskDefinition=task_definition)["taskDefinition"]


@EcsTaskDefinitionErrorHandler.common_error_handler("delete task definitions {task_definitions}")
def delete_task_definitions(client, task_definitions: List[str]) -> Dict[str, Any]:
    """Deletes up to 10 INACTIVE task definitions. Per-revision problems are returned in failures."""
    return client.delete_task_definitions(taskDefinitions=task_definitions)


@EcsErrorHandler.common_error_handler("tag resource {arn}")
@AWSRetry.jittered_backoff()
def tag_ecs_resource(client, arn: str, tags: Dict[str, str]) -> None:
    client.tag_resource(resourceArn=arn, tags=ansible_dict_to_boto3_tag_list(tags, "key", "value"))


@EcsErrorHandler.common_error_handler("untag resource {arn}")
@AWSRetry.jittered_backoff()
def untag_ecs_resource(client, arn: str, tag_keys: List[str]) -> None:
    client.untag_resource(resourceArn=arn, tagKeys=tag_keys)


def ensure_ecs_tags(
    client, arn: str, current_tags: Dict[str, str], tags: Optional[Dict[str, str]], purge_tags: bool, check_mode: bool
) -> Tuple[bool, Dict[str, str]]:
    """Brings the tags of an ECS resource to the desired state.

    Returns whether anything changed (or would have, in check mode) and the resulting tags.
    """
    if tags is None:
        return False, current_tags
    tags_to_add, tags_to_remove = compare_aws_tags(current_tags, tags, purge_tags)
    if not tags_to_add and not tags_to_remove:
        return False, current_tags
    if not check_mode:
        if tags_to_remove:
            untag_ecs_resource(client, arn, tags_to_remove)
        if tags_to_add:
            tag_ecs_resource(client, arn, tags_to_add)
    result = {key: value for key, value in current_tags.items() if key not in tags_to_remove}
    result.update(tags_to_add)
    return True, result


def get_ecs_waiter(client, waiter_name: str) -> Any:
    return _waiters.waiter_factory.get_waiter(client, waiter_name)
