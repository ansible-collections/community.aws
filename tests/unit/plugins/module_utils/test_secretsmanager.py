# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    import boto3
    import botocore
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils import secretsmanager
from ansible_collections.community.aws.plugins.module_utils._secretsmanager import waiters

MODULE_UTILS = "ansible_collections.community.aws.plugins.module_utils.secretsmanager"
SECRET = "test-secret"


def client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": "error"}}, "operation")


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestReadWrappers:
    @pytest.mark.parametrize(
        ("wrapper", "client_method"),
        [
            pytest.param(secretsmanager.describe_secret, "describe_secret", id="describe_secret"),
            pytest.param(secretsmanager.get_secret_value, "get_secret_value", id="get_secret_value"),
            pytest.param(secretsmanager.get_restored_secret_value, "get_secret_value", id="get_restored_secret_value"),
        ],
    )
    def test_success(self, client, wrapper, client_method):
        getattr(client, client_method).return_value = {"Name": SECRET}

        assert wrapper(client, SECRET) == {"Name": SECRET}
        getattr(client, client_method).assert_called_once_with(SecretId=SECRET)

    @pytest.mark.parametrize(
        ("wrapper", "client_method"),
        [
            pytest.param(secretsmanager.describe_secret, "describe_secret", id="describe_secret"),
            pytest.param(secretsmanager.get_secret_value, "get_secret_value", id="get_secret_value"),
            pytest.param(secretsmanager.get_resource_policy, "get_resource_policy", id="get_resource_policy"),
            pytest.param(
                secretsmanager.get_restored_resource_policy, "get_resource_policy", id="get_restored_resource_policy"
            ),
        ],
    )
    def test_missing_returns_none(self, client, wrapper, client_method):
        getattr(client, client_method).side_effect = client_error("ResourceNotFoundException")

        assert wrapper(client, SECRET) is None

    @pytest.mark.parametrize(
        ("wrapper", "client_method"),
        [
            pytest.param(secretsmanager.describe_secret, "describe_secret", id="describe_secret"),
            pytest.param(secretsmanager.get_secret_value, "get_secret_value", id="get_secret_value"),
            pytest.param(secretsmanager.get_resource_policy, "get_resource_policy", id="get_resource_policy"),
        ],
    )
    def test_other_error_raises(self, client, wrapper, client_method):
        getattr(client, client_method).side_effect = client_error("AccessDeniedException")

        with pytest.raises(secretsmanager.AnsibleSecretsManagerError, match=f"Failed to .* {SECRET}"):
            wrapper(client, SECRET)

    @pytest.mark.parametrize(
        ("wrapper", "client_method", "response", "expected"),
        [
            pytest.param(
                secretsmanager.get_restored_secret_value,
                "get_secret_value",
                {"SecretString": "v"},
                {"SecretString": "v"},
                id="get_restored_secret_value",
            ),
            pytest.param(
                secretsmanager.get_restored_resource_policy,
                "get_resource_policy",
                {"ResourcePolicy": "{}"},
                "{}",
                id="get_restored_resource_policy",
            ),
        ],
    )
    @patch("time.sleep")
    def test_restored_readers_retry_while_marked_for_deletion(
        self, sleep, client, wrapper, client_method, response, expected
    ):
        getattr(client, client_method).side_effect = [client_error("InvalidRequestException"), response]

        assert wrapper(client, SECRET) == expected
        assert getattr(client, client_method).call_count == 2

    @patch("time.sleep")
    def test_plain_reader_does_not_retry_invalid_request(self, sleep, client):
        client.get_secret_value.side_effect = client_error("InvalidRequestException")

        with pytest.raises(secretsmanager.AnsibleSecretsManagerError):
            secretsmanager.get_secret_value(client, SECRET)

        assert client.get_secret_value.call_count == 1

    def test_get_kms_key_arn(self, client):
        client.describe_key.return_value = {"KeyMetadata": {"Arn": "arn:aws:kms:us-east-1:123456789012:key/k"}}

        assert secretsmanager.get_kms_key_arn(client, "alias/k") == "arn:aws:kms:us-east-1:123456789012:key/k"
        client.describe_key.assert_called_once_with(KeyId="alias/k")

    def test_get_kms_key_arn_missing(self, client):
        client.describe_key.side_effect = client_error("NotFoundException")

        assert secretsmanager.get_kms_key_arn(client, "alias/k") is None

    def test_get_kms_key_arn_error(self, client):
        client.describe_key.side_effect = client_error("AccessDeniedException")

        with pytest.raises(secretsmanager.AnsibleSecretsManagerError, match="Failed to describe KMS key alias/k"):
            secretsmanager.get_kms_key_arn(client, "alias/k")

    def test_get_resource_policy_returns_policy(self, client):
        client.get_resource_policy.return_value = {"Name": SECRET, "ResourcePolicy": '{"Version": "2012-10-17"}'}

        assert secretsmanager.get_resource_policy(client, SECRET) == '{"Version": "2012-10-17"}'

    def test_get_resource_policy_without_policy(self, client):
        client.get_resource_policy.return_value = {"Name": SECRET}

        assert secretsmanager.get_resource_policy(client, SECRET) is None


class TestWriteWrappers:
    @pytest.mark.parametrize(
        ("wrapper", "args", "client_method", "expected_kwargs"),
        [
            pytest.param(
                secretsmanager.create_secret,
                dict(name=SECRET, SecretString="value"),
                "create_secret",
                dict(Name=SECRET, SecretString="value"),
                id="create_secret",
            ),
            pytest.param(
                secretsmanager.update_secret,
                dict(secret_id=SECRET, Description="new"),
                "update_secret",
                dict(SecretId=SECRET, Description="new"),
                id="update_secret",
            ),
            pytest.param(
                secretsmanager.restore_secret,
                dict(secret_id=SECRET),
                "restore_secret",
                dict(SecretId=SECRET),
                id="restore_secret",
            ),
            pytest.param(
                secretsmanager.delete_secret,
                dict(secret_id=SECRET, recovery_window=7),
                "delete_secret",
                dict(SecretId=SECRET, RecoveryWindowInDays=7),
                id="delete_secret_recovery_window",
            ),
            pytest.param(
                secretsmanager.delete_secret,
                dict(secret_id=SECRET, recovery_window=0),
                "delete_secret",
                dict(SecretId=SECRET, ForceDeleteWithoutRecovery=True),
                id="delete_secret_force",
            ),
            pytest.param(
                secretsmanager.put_resource_policy,
                dict(secret_id=SECRET, policy="{}"),
                "put_resource_policy",
                dict(SecretId=SECRET, ResourcePolicy="{}"),
                id="put_resource_policy",
            ),
            pytest.param(
                secretsmanager.delete_resource_policy,
                dict(secret_id=SECRET),
                "delete_resource_policy",
                dict(SecretId=SECRET),
                id="delete_resource_policy",
            ),
            pytest.param(
                secretsmanager.rotate_secret,
                dict(secret_id=SECRET, lambda_arn="arn:lambda", rotation_rules={"AutomaticallyAfterDays": 30}),
                "rotate_secret",
                dict(
                    SecretId=SECRET,
                    RotationLambdaARN="arn:lambda",
                    RotationRules={"AutomaticallyAfterDays": 30},
                    RotateImmediately=True,
                ),
                id="rotate_secret",
            ),
            pytest.param(
                secretsmanager.cancel_rotate_secret,
                dict(secret_id=SECRET),
                "cancel_rotate_secret",
                dict(SecretId=SECRET),
                id="cancel_rotate_secret",
            ),
            pytest.param(
                secretsmanager.tag_secret,
                dict(secret_id=SECRET, tags={"env": "test"}),
                "tag_resource",
                dict(SecretId=SECRET, Tags=[{"Key": "env", "Value": "test"}]),
                id="tag_secret",
            ),
            pytest.param(
                secretsmanager.untag_secret,
                dict(secret_id=SECRET, tag_keys=["env"]),
                "untag_resource",
                dict(SecretId=SECRET, TagKeys=["env"]),
                id="untag_secret",
            ),
            pytest.param(
                secretsmanager.replicate_secret_to_regions,
                dict(secret_id=SECRET, replica_regions=[{"Region": "us-east-2"}]),
                "replicate_secret_to_regions",
                dict(SecretId=SECRET, AddReplicaRegions=[{"Region": "us-east-2"}]),
                id="replicate_secret_to_regions",
            ),
            pytest.param(
                secretsmanager.remove_regions_from_replication,
                dict(secret_id=SECRET, regions=["us-east-2"]),
                "remove_regions_from_replication",
                dict(SecretId=SECRET, RemoveReplicaRegions=["us-east-2"]),
                id="remove_regions_from_replication",
            ),
            pytest.param(
                secretsmanager.stop_replication_to_replica,
                dict(secret_id=SECRET),
                "stop_replication_to_replica",
                dict(SecretId=SECRET),
                id="stop_replication_to_replica",
            ),
        ],
    )
    def test_success_and_error(self, client, wrapper, args, client_method, expected_kwargs):
        wrapper(client, **args)
        getattr(client, client_method).assert_called_once_with(**expected_kwargs)

        getattr(client, client_method).side_effect = client_error("InvalidRequestException")
        with pytest.raises(secretsmanager.AnsibleSecretsManagerError, match="Failed to "):
            wrapper(client, **args)

    @pytest.mark.parametrize(
        ("wrapper", "args", "client_method"),
        [
            pytest.param(
                secretsmanager.delete_secret,
                dict(secret_id=SECRET, recovery_window=7),
                "delete_secret",
                id="delete_secret",
            ),
            pytest.param(
                secretsmanager.delete_resource_policy,
                dict(secret_id=SECRET),
                "delete_resource_policy",
                id="delete_resource_policy",
            ),
        ],
    )
    def test_delete_missing_returns_false(self, client, wrapper, args, client_method):
        getattr(client, client_method).side_effect = client_error("ResourceNotFoundException")

        assert wrapper(client, **args) is False


class TestWaitForSecretDeleted:
    def test_model(self):
        acceptors = waiters.SecretsManagerWaiterFactory()._waiter_model_data["secret_deleted"]["acceptors"]

        assert acceptors == [dict(state="success", matcher="error", expected="ResourceNotFoundException")]

    @patch(f"{MODULE_UTILS}._waiters.waiter_factory")
    def test_waits_with_timeout(self, waiter_factory, client):
        waiter = waiter_factory.get_waiter.return_value

        secretsmanager.wait_for_secret_deleted(client, SECRET, timeout=30)

        waiter_factory.get_waiter.assert_called_once_with(client, "secret_deleted")
        waiter.wait.assert_called_once_with(SecretId=SECRET, WaiterConfig={"Delay": 2, "MaxAttempts": 16})

    @patch(f"{MODULE_UTILS}._waiters.waiter_factory")
    def test_timeout_raises(self, waiter_factory, client):
        waiter_factory.get_waiter.return_value.wait.side_effect = botocore.exceptions.WaiterError(
            name="secret_deleted", reason="Max attempts exceeded", last_response={}
        )

        with pytest.raises(secretsmanager.AnsibleSecretsManagerError, match="Timeout trying to wait for secret"):
            secretsmanager.wait_for_secret_deleted(client, SECRET, timeout=30)

    def test_real_waiter_is_built(self):
        client = boto3.client(
            "secretsmanager", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x"
        )

        waiter = waiters.waiter_factory.get_waiter(client, "secret_deleted")

        assert waiter.name == "secret_deleted"
