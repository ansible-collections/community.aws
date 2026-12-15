# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict
    from typing import List
    from typing import Optional
    from typing import Union

from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list

from .common import SecretsManagerErrorHandler


@SecretsManagerErrorHandler.list_error_handler("describe secret {secret_id}")
@AWSRetry.jittered_backoff()
def describe_secret(client, secret_id: str) -> Optional[Dict[str, Any]]:
    return client.describe_secret(SecretId=secret_id)


@SecretsManagerErrorHandler.list_error_handler("get value of secret {secret_id}")
@AWSRetry.jittered_backoff()
def get_secret_value(client, secret_id: str) -> Optional[Dict[str, Any]]:
    return client.get_secret_value(SecretId=secret_id)


@SecretsManagerErrorHandler.list_error_handler("get resource policy of secret {secret_id}")
@AWSRetry.jittered_backoff()
def get_resource_policy(client, secret_id: str) -> Optional[str]:
    return client.get_resource_policy(SecretId=secret_id).get("ResourcePolicy")


# Right after RestoreSecret, reads keep failing with InvalidRequestException ("marked for deletion") for
# a while, even once DescribeSecret shows the secret restored. Only use these straight after a restore:
# InvalidRequestException has other, permanent causes.
@SecretsManagerErrorHandler.list_error_handler("get value of restored secret {secret_id}")
@AWSRetry.jittered_backoff(catch_extra_error_codes=["InvalidRequestException"])
def get_restored_secret_value(client, secret_id: str) -> Optional[Dict[str, Any]]:
    return client.get_secret_value(SecretId=secret_id)


@SecretsManagerErrorHandler.list_error_handler("get resource policy of restored secret {secret_id}")
@AWSRetry.jittered_backoff(catch_extra_error_codes=["InvalidRequestException"])
def get_restored_resource_policy(client, secret_id: str) -> Optional[str]:
    return client.get_resource_policy(SecretId=secret_id).get("ResourcePolicy")


@SecretsManagerErrorHandler.common_error_handler("create secret {name}")
def create_secret(client, name: str, **params: Any) -> Dict[str, Any]:
    return client.create_secret(Name=name, **params)


@SecretsManagerErrorHandler.common_error_handler("update secret {secret_id}")
def update_secret(client, secret_id: str, **params: Any) -> Dict[str, Any]:
    return client.update_secret(SecretId=secret_id, **params)


@SecretsManagerErrorHandler.common_error_handler("restore secret {secret_id}")
def restore_secret(client, secret_id: str) -> Dict[str, Any]:
    return client.restore_secret(SecretId=secret_id)


@SecretsManagerErrorHandler.deletion_error_handler("delete secret {secret_id}")
def delete_secret(client, secret_id: str, recovery_window: int) -> Union[Dict[str, Any], bool]:
    # Returns False when the secret is already gone.
    if recovery_window == 0:
        return client.delete_secret(SecretId=secret_id, ForceDeleteWithoutRecovery=True)
    return client.delete_secret(SecretId=secret_id, RecoveryWindowInDays=recovery_window)


@SecretsManagerErrorHandler.common_error_handler("put resource policy on secret {secret_id}")
def put_resource_policy(client, secret_id: str, policy: str) -> Dict[str, Any]:
    return client.put_resource_policy(SecretId=secret_id, ResourcePolicy=policy)


@SecretsManagerErrorHandler.deletion_error_handler("delete resource policy of secret {secret_id}")
def delete_resource_policy(client, secret_id: str) -> bool:
    client.delete_resource_policy(SecretId=secret_id)
    return True


@SecretsManagerErrorHandler.common_error_handler("enable rotation of secret {secret_id}")
def rotate_secret(
    client, secret_id: str, lambda_arn: str, rotation_rules: Dict[str, Any], rotate_immediately: bool = True
) -> Dict[str, Any]:
    return client.rotate_secret(
        SecretId=secret_id,
        RotationLambdaARN=lambda_arn,
        RotationRules=rotation_rules,
        RotateImmediately=rotate_immediately,
    )


@SecretsManagerErrorHandler.common_error_handler("cancel rotation of secret {secret_id}")
def cancel_rotate_secret(client, secret_id: str) -> Dict[str, Any]:
    return client.cancel_rotate_secret(SecretId=secret_id)


@SecretsManagerErrorHandler.common_error_handler("tag secret {secret_id}")
def tag_secret(client, secret_id: str, tags: Dict[str, str]) -> None:
    client.tag_resource(SecretId=secret_id, Tags=ansible_dict_to_boto3_tag_list(tags))


@SecretsManagerErrorHandler.common_error_handler("untag secret {secret_id}")
def untag_secret(client, secret_id: str, tag_keys: List[str]) -> None:
    client.untag_resource(SecretId=secret_id, TagKeys=tag_keys)


@SecretsManagerErrorHandler.common_error_handler("replicate secret {secret_id}")
def replicate_secret_to_regions(client, secret_id: str, replica_regions: List[Dict[str, str]]) -> Dict[str, Any]:
    return client.replicate_secret_to_regions(SecretId=secret_id, AddReplicaRegions=replica_regions)


@SecretsManagerErrorHandler.common_error_handler("remove regions from replication of secret {secret_id}")
def remove_regions_from_replication(client, secret_id: str, regions: List[str]) -> Dict[str, Any]:
    return client.remove_regions_from_replication(SecretId=secret_id, RemoveReplicaRegions=regions)


@SecretsManagerErrorHandler.common_error_handler("promote replica of secret {secret_id}")
def stop_replication_to_replica(client, secret_id: str) -> Dict[str, Any]:
    # Must be called with a client for the replica's region.
    return client.stop_replication_to_replica(SecretId=secret_id)
