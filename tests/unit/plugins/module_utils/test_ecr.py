# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils import ecr

NAME = "my-repo"
REGISTRY_ID = "123456789012"


def _client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": code}}, "operation")


@pytest.mark.parametrize(
    "registry_id,expected_kwargs",
    [(None, {}), (REGISTRY_ID, {"registryId": REGISTRY_ID})],
)
def test_get_repository_found(registry_id, expected_kwargs):
    client = MagicMock()
    client.describe_repositories.return_value = {"repositories": [{"repositoryName": NAME}]}

    assert ecr.get_repository(client, NAME, registry_id) == {"repositoryName": NAME}
    client.describe_repositories.assert_called_once_with(repositoryNames=[NAME], **expected_kwargs)


def test_get_repository_empty_response():
    client = MagicMock()
    client.describe_repositories.return_value = {"repositories": []}

    assert ecr.get_repository(client, NAME) is None


@pytest.mark.parametrize(
    "func,method",
    [
        (ecr.get_repository, "describe_repositories"),
        (ecr.get_repository_policy, "get_repository_policy"),
        (ecr.get_lifecycle_policy, "get_lifecycle_policy"),
    ],
)
@pytest.mark.parametrize(
    "code",
    ["RepositoryNotFoundException", "RepositoryPolicyNotFoundException", "LifecyclePolicyNotFoundException"],
)
def test_get_missing_returns_none(func, method, code):
    client = MagicMock()
    getattr(client, method).side_effect = _client_error(code)

    assert func(client, NAME) is None


def test_get_policies_return_text():
    client = MagicMock()
    client.get_repository_policy.return_value = {"policyText": "{}"}
    client.get_lifecycle_policy.return_value = {"lifecyclePolicyText": '{"rules": []}'}

    assert ecr.get_repository_policy(client, NAME, REGISTRY_ID) == "{}"
    assert ecr.get_lifecycle_policy(client, NAME, REGISTRY_ID) == '{"rules": []}'
    client.get_repository_policy.assert_called_once_with(repositoryName=NAME, registryId=REGISTRY_ID)
    client.get_lifecycle_policy.assert_called_once_with(repositoryName=NAME, registryId=REGISTRY_ID)


def test_get_kms_key_arn():
    client = MagicMock()
    client.describe_key.return_value = {"KeyMetadata": {"Arn": "arn:aws:kms:eu-west-1:123456789012:key/abc"}}

    assert ecr.get_kms_key_arn(client, "alias/my-key") == "arn:aws:kms:eu-west-1:123456789012:key/abc"
    client.describe_key.assert_called_once_with(KeyId="alias/my-key")


def test_create_repository():
    client = MagicMock()
    client.create_repository.return_value = {"repository": {"repositoryName": NAME}}

    assert ecr.create_repository(client, repositoryName=NAME, imageTagMutability="MUTABLE") == {"repositoryName": NAME}
    client.create_repository.assert_called_once_with(repositoryName=NAME, imageTagMutability="MUTABLE")


@pytest.mark.parametrize(
    "func,args,method,expected_kwargs",
    [
        (ecr.delete_repository, (NAME, True, REGISTRY_ID), "delete_repository", {"force": True}),
        (ecr.delete_repository_policy, (NAME, REGISTRY_ID), "delete_repository_policy", {}),
        (ecr.delete_lifecycle_policy, (NAME, REGISTRY_ID), "delete_lifecycle_policy", {}),
    ],
)
def test_delete_wrappers(func, args, method, expected_kwargs):
    client = MagicMock()

    assert func(client, *args) is True
    getattr(client, method).assert_called_once_with(repositoryName=NAME, registryId=REGISTRY_ID, **expected_kwargs)


@pytest.mark.parametrize(
    "func,args",
    [
        (ecr.delete_repository, (NAME, False)),
        (ecr.delete_repository_policy, (NAME,)),
        (ecr.delete_lifecycle_policy, (NAME,)),
    ],
)
def test_delete_wrappers_missing_returns_false(func, args):
    client = MagicMock()
    for method in ("delete_repository", "delete_repository_policy", "delete_lifecycle_policy"):
        getattr(client, method).side_effect = _client_error("RepositoryNotFoundException")

    assert func(client, *args) is False


@pytest.mark.parametrize(
    "func,args,method,expected_kwargs",
    [
        (
            ecr.update_repository_policy,
            (NAME, "{}", True),
            "set_repository_policy",
            {"policyText": "{}", "force": True},
        ),
        (ecr.update_lifecycle_policy, (NAME, "{}"), "put_lifecycle_policy", {"lifecyclePolicyText": "{}"}),
        (
            ecr.update_image_tag_mutability,
            (NAME, "IMMUTABLE"),
            "put_image_tag_mutability",
            {"imageTagMutability": "IMMUTABLE"},
        ),
        (
            ecr.update_image_scanning_configuration,
            (NAME, True),
            "put_image_scanning_configuration",
            {"imageScanningConfiguration": {"scanOnPush": True}},
        ),
    ],
)
def test_update_wrappers(func, args, method, expected_kwargs):
    client = MagicMock()
    getattr(client, method).return_value = {"repositoryName": NAME}

    assert func(client, *args) == {"repositoryName": NAME}
    getattr(client, method).assert_called_once_with(repositoryName=NAME, **expected_kwargs)


@pytest.mark.parametrize(
    "func,args,method",
    [
        (ecr.get_repository, (NAME,), "describe_repositories"),
        (ecr.get_repository_policy, (NAME,), "get_repository_policy"),
        (ecr.get_lifecycle_policy, (NAME,), "get_lifecycle_policy"),
        (ecr.get_kms_key_arn, ("alias/my-key",), "describe_key"),
        (ecr.create_repository, (), "create_repository"),
        (ecr.delete_repository, (NAME, False), "delete_repository"),
        (ecr.delete_repository_policy, (NAME,), "delete_repository_policy"),
        (ecr.delete_lifecycle_policy, (NAME,), "delete_lifecycle_policy"),
        (ecr.update_repository_policy, (NAME, "{}", False), "set_repository_policy"),
        (ecr.update_lifecycle_policy, (NAME, "{}"), "put_lifecycle_policy"),
        (ecr.update_image_tag_mutability, (NAME, "MUTABLE"), "put_image_tag_mutability"),
        (ecr.update_image_scanning_configuration, (NAME, False), "put_image_scanning_configuration"),
        (ecr.list_repository_tags, ("arn",), "list_tags_for_resource"),
        (ecr.tag_repository, ("arn", {"k": "v"}), "tag_resource"),
        (ecr.untag_repository, ("arn", ["k"]), "untag_resource"),
    ],
)
def test_wrappers_raise_ansible_ecr_error(func, args, method):
    client = MagicMock()
    getattr(client, method).side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecr.AnsibleEcrError):
        func(client, *args)


def test_list_repository_tags():
    client = MagicMock()
    client.list_tags_for_resource.return_value = {"tags": [{"Key": "Env", "Value": "prod"}]}

    assert ecr.list_repository_tags(client, "arn") == {"Env": "prod"}
    client.list_tags_for_resource.assert_called_once_with(resourceArn="arn")


def test_list_repository_tags_missing_returns_none():
    client = MagicMock()
    client.list_tags_for_resource.side_effect = _client_error("RepositoryNotFoundException")

    assert ecr.list_repository_tags(client, "arn") is None


def test_tag_and_untag_repository():
    client = MagicMock()

    ecr.tag_repository(client, "arn", {"Env": "prod"})
    ecr.untag_repository(client, "arn", ["Old"])

    client.tag_resource.assert_called_once_with(resourceArn="arn", tags=[{"Key": "Env", "Value": "prod"}])
    client.untag_resource.assert_called_once_with(resourceArn="arn", tagKeys=["Old"])
