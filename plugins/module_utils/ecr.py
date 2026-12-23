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


class AnsibleEcrError(AnsibleAWSError):
    pass


class EcrErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = AnsibleEcrError

    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code(
            [
                "RepositoryNotFoundException",
                "RepositoryPolicyNotFoundException",
                "LifecyclePolicyNotFoundException",
            ]
        )


def _registry_kwargs(registry_id: Optional[str]) -> Dict[str, str]:
    if not registry_id:
        return {}
    return {"registryId": registry_id}


@EcrErrorHandler.list_error_handler("describe repository {name}", None)
@AWSRetry.jittered_backoff()
def get_repository(client, name: str, registry_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    repositories = client.describe_repositories(repositoryNames=[name], **_registry_kwargs(registry_id)).get(
        "repositories"
    )
    return repositories[0] if repositories else None


@EcrErrorHandler.list_error_handler("get policy for repository {name}", None)
@AWSRetry.jittered_backoff()
def get_repository_policy(client, name: str, registry_id: Optional[str] = None) -> Optional[str]:
    return client.get_repository_policy(repositoryName=name, **_registry_kwargs(registry_id)).get("policyText")


@EcrErrorHandler.list_error_handler("get lifecycle policy for repository {name}", None)
@AWSRetry.jittered_backoff()
def get_lifecycle_policy(client, name: str, registry_id: Optional[str] = None) -> Optional[str]:
    return client.get_lifecycle_policy(repositoryName=name, **_registry_kwargs(registry_id)).get("lifecyclePolicyText")


@EcrErrorHandler.list_error_handler("list tags for repository {arn}", None)
@AWSRetry.jittered_backoff()
def list_repository_tags(client, arn: str) -> Optional[Dict[str, str]]:
    return boto3_tag_list_to_ansible_dict(client.list_tags_for_resource(resourceArn=arn).get("tags", []))


@EcrErrorHandler.common_error_handler("tag repository {arn}")
@AWSRetry.jittered_backoff()
def tag_repository(client, arn: str, tags: Dict[str, str]) -> None:
    client.tag_resource(resourceArn=arn, tags=ansible_dict_to_boto3_tag_list(tags))


@EcrErrorHandler.common_error_handler("untag repository {arn}")
@AWSRetry.jittered_backoff()
def untag_repository(client, arn: str, tag_keys: List[str]) -> None:
    client.untag_resource(resourceArn=arn, tagKeys=tag_keys)


@EcrErrorHandler.common_error_handler("describe KMS key {key_id}")
@AWSRetry.jittered_backoff()
def get_kms_key_arn(kms_client, key_id: str) -> str:
    return kms_client.describe_key(KeyId=key_id)["KeyMetadata"]["Arn"]


@EcrErrorHandler.common_error_handler("create repository")
def create_repository(client, **params: Any) -> Dict[str, Any]:
    return client.create_repository(**params)["repository"]


@EcrErrorHandler.deletion_error_handler("delete repository {name}")
def delete_repository(client, name: str, force: bool, registry_id: Optional[str] = None) -> bool:
    client.delete_repository(repositoryName=name, force=force, **_registry_kwargs(registry_id))
    return True


@EcrErrorHandler.common_error_handler("set policy for repository {name}")
def update_repository_policy(
    client, name: str, policy_text: str, force: bool, registry_id: Optional[str] = None
) -> Dict[str, Any]:
    return client.set_repository_policy(
        repositoryName=name, policyText=policy_text, force=force, **_registry_kwargs(registry_id)
    )


@EcrErrorHandler.deletion_error_handler("delete policy for repository {name}")
def delete_repository_policy(client, name: str, registry_id: Optional[str] = None) -> bool:
    client.delete_repository_policy(repositoryName=name, **_registry_kwargs(registry_id))
    return True


@EcrErrorHandler.common_error_handler("put lifecycle policy for repository {name}")
def update_lifecycle_policy(client, name: str, policy_text: str, registry_id: Optional[str] = None) -> Dict[str, Any]:
    return client.put_lifecycle_policy(
        repositoryName=name, lifecyclePolicyText=policy_text, **_registry_kwargs(registry_id)
    )


@EcrErrorHandler.deletion_error_handler("delete lifecycle policy for repository {name}")
def delete_lifecycle_policy(client, name: str, registry_id: Optional[str] = None) -> bool:
    client.delete_lifecycle_policy(repositoryName=name, **_registry_kwargs(registry_id))
    return True


@EcrErrorHandler.common_error_handler("set image tag mutability for repository {name}")
def update_image_tag_mutability(
    client, name: str, image_tag_mutability: str, registry_id: Optional[str] = None
) -> Dict[str, Any]:
    return client.put_image_tag_mutability(
        repositoryName=name, imageTagMutability=image_tag_mutability, **_registry_kwargs(registry_id)
    )


@EcrErrorHandler.common_error_handler("set image scanning configuration for repository {name}")
def update_image_scanning_configuration(
    client, name: str, scan_on_push: bool, registry_id: Optional[str] = None
) -> Dict[str, Any]:
    return client.put_image_scanning_configuration(
        repositoryName=name,
        imageScanningConfiguration={"scanOnPush": scan_on_push},
        **_registry_kwargs(registry_id),
    )
