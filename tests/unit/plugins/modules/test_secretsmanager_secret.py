# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import MagicMock
from unittest.mock import call
from unittest.mock import patch

import pytest

try:
    import botocore
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils.secretsmanager import AnsibleSecretsManagerError
from ansible_collections.community.aws.plugins.modules import secretsmanager_secret

MOD = "ansible_collections.community.aws.plugins.modules.secretsmanager_secret"

NAME = "test-secret"
VALUE = "Test12345"
ARN = "arn:aws:secretsmanager:us-east-1:123456789012:secret:test-secret-AbCdEf"
LAMBDA_ARN = "arn:aws:lambda:us-east-1:123456789012:function:rotate"
POLICY = '{"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]}'

WRAPPERS = [
    "cancel_rotate_secret",
    "create_secret",
    "delete_resource_policy",
    "delete_secret",
    "describe_secret",
    "get_kms_key_arn",
    "get_resource_policy",
    "get_restored_resource_policy",
    "get_restored_secret_value",
    "get_secret_value",
    "put_resource_policy",
    "remove_regions_from_replication",
    "replicate_secret_to_regions",
    "restore_secret",
    "rotate_secret",
    "stop_replication_to_replica",
    "tag_secret",
    "untag_secret",
    "update_secret",
    "wait_for_secret_deleted",
]
WRITES = [
    "cancel_rotate_secret",
    "create_secret",
    "delete_resource_policy",
    "delete_secret",
    "put_resource_policy",
    "remove_regions_from_replication",
    "replicate_secret_to_regions",
    "restore_secret",
    "rotate_secret",
    "stop_replication_to_replica",
    "tag_secret",
    "untag_secret",
    "update_secret",
]


class AnsibleFailJson(Exception):
    """Raised by the mocked module.fail_json to halt execution like the real one does"""


def default_params(**overrides):
    params = dict(
        name=NAME,
        state="present",
        overwrite=True,
        description=None,
        replica=None,
        kms_key_id=None,
        secret_type="string",
        secret=VALUE,
        json_secret=None,
        resource_policy=None,
        tags=None,
        purge_tags=True,
        rotation_lambda=None,
        rotation_interval=30,
        recovery_window=30,
        replication_action=None,
        target_region=None,
        remove_replica_regions=None,
        wait_timeout=60,
    )
    params.update(overrides)
    return params


def make_module(check_mode=False, **overrides):
    module = MagicMock()
    module.params = default_params(**overrides)
    module.check_mode = check_mode
    module.fail_json.side_effect = AnsibleFailJson
    module.fail_json_aws.side_effect = AnsibleFailJson
    module.fail_json_aws_error.side_effect = AnsibleFailJson
    return module


def make_secret(**overrides):
    secret = {"ARN": ARN, "Name": NAME, "VersionIdsToStages": {"v1": ["AWSCURRENT"]}}
    secret.update(overrides)
    return secret


def assert_no_writes(aws):
    for name in WRITES:
        getattr(aws, name).assert_not_called()


@pytest.fixture(name="aws")
def fixture_aws():
    with ExitStack() as stack:
        mocks = {name: stack.enter_context(patch(f"{MOD}.{name}")) for name in WRAPPERS}
        mocks["get_resource_policy"].return_value = None
        mocks["get_secret_value"].return_value = {"SecretString": VALUE}
        mocks["get_restored_resource_policy"].return_value = None
        mocks["get_restored_secret_value"].return_value = {"SecretString": VALUE}
        mocks["get_kms_key_arn"].side_effect = lambda client, key_id: f"arn:{key_id}"
        mocks["describe_secret"].return_value = make_secret(Description="described")
        yield SimpleNamespace(**mocks)


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestFormatSecret:
    def test_none(self):
        assert secretsmanager_secret._format_secret(None) == {}

    def test_with_tags(self):
        secret = make_secret(
            Tags=[{"Key": "CamelKey", "Value": "v"}],
            ResponseMetadata={"RequestId": "id"},
        )

        result = secretsmanager_secret._format_secret(secret)

        assert result["arn"] == ARN
        assert result["version_ids_to_stages"] == {"v1": ["AWSCURRENT"]}
        assert result["tags"] == [{"key": "CamelKey", "value": "v"}]
        assert result["tags_dict"] == {"CamelKey": "v"}
        assert "response_metadata" not in result

    def test_without_tags(self):
        result = secretsmanager_secret._format_secret(make_secret())

        assert "tags" not in result
        assert "tags_dict" not in result


class TestReplicaHelpers:
    @pytest.mark.parametrize(
        ("current", "region", "expected"),
        [
            pytest.param({"ReplicationStatus": [{"Region": "us-east-2"}]}, "us-east-2", True, id="found"),
            pytest.param({"ReplicationStatus": [{"Region": "us-east-2"}]}, "eu-west-1", False, id="not_found"),
            pytest.param({"ReplicationStatus": []}, "us-east-2", False, id="empty"),
            pytest.param({}, "us-east-2", False, id="missing_key"),
        ],
    )
    def test_is_replica_in_region(self, current, region, expected):
        assert secretsmanager_secret._is_replica_in_region(current, region) is expected

    @pytest.mark.parametrize(
        ("current", "expected"),
        [
            pytest.param({"ARN": ARN}, True, id="no_primary_region"),
            pytest.param({"ARN": ARN, "PrimaryRegion": "us-east-1"}, True, id="primary"),
            pytest.param({"ARN": ARN, "PrimaryRegion": "us-west-2"}, False, id="replica"),
            pytest.param({"ARN": "invalid", "PrimaryRegion": "us-west-2"}, False, id="invalid_arn"),
            pytest.param({"PrimaryRegion": "us-west-2"}, False, id="no_arn"),
        ],
    )
    def test_is_primary_secret(self, current, expected):
        assert secretsmanager_secret._is_primary_secret(current) is expected


class TestCreateParams:
    def test_minimal(self):
        params = default_params()

        assert secretsmanager_secret._create_params(params) == {"SecretString": VALUE}

    def test_no_value(self):
        params = default_params(secret="")

        assert secretsmanager_secret._create_params(params) == {}

    def test_full(self):
        params = default_params(
            description="desc",
            kms_key_id="alias/my-key",
            replica=[{"region": "us-east-2", "kms_key_id": None}, {"region": "eu-west-1", "kms_key_id": "alias/k"}],
            tags={"env": "test"},
            secret_type="binary",
        )

        assert secretsmanager_secret._create_params(params) == {
            "Description": "desc",
            "KmsKeyId": "alias/my-key",
            "AddReplicaRegions": [{"Region": "us-east-2"}, {"Region": "eu-west-1", "KmsKeyId": "alias/k"}],
            "Tags": [{"Key": "env", "Value": "test"}],
            "SecretBinary": VALUE,
        }

    def test_json_secret(self):
        params = default_params(secret="", json_secret='{"key": "value"}')

        assert secretsmanager_secret._create_params(params) == {"SecretString": '{"key": "value"}'}


class TestSecretParamsToUpdate:
    @pytest.mark.parametrize(
        ("overrides", "current", "current_value", "expected"),
        [
            pytest.param(
                dict(),
                make_secret(Description="existing", KmsKeyId="alias/existing"),
                {"SecretString": VALUE},
                {},
                id="omitted_description_and_kms_not_managed",
            ),
            pytest.param(
                dict(description="new"),
                make_secret(Description="old"),
                {"SecretString": VALUE},
                {"Description": "new"},
                id="description_changed",
            ),
            pytest.param(
                dict(description=""),
                make_secret(Description="old"),
                {"SecretString": VALUE},
                {"Description": ""},
                id="description_cleared",
            ),
            pytest.param(
                dict(description=""),
                make_secret(),
                {"SecretString": VALUE},
                {},
                id="description_already_empty",
            ),
            pytest.param(
                dict(secret="new"),
                make_secret(),
                {"SecretString": VALUE},
                {"SecretString": "new"},
                id="value_changed",
            ),
            pytest.param(
                dict(secret_type="binary"),
                make_secret(),
                {"SecretBinary": VALUE.encode()},
                {},
                id="binary_unchanged",
            ),
            pytest.param(
                dict(secret_type="binary", secret="new"),
                make_secret(),
                {"SecretBinary": VALUE.encode()},
                {"SecretBinary": "new"},
                id="binary_changed",
            ),
            pytest.param(
                dict(secret=""),
                make_secret(),
                None,
                {},
                id="value_not_managed",
            ),
            pytest.param(
                dict(overwrite=False, description="new", secret="new"),
                make_secret(Description="old"),
                None,
                {},
                id="overwrite_false",
            ),
        ],
    )
    def test_params_to_update(self, overrides, current, current_value, expected):
        params = default_params(**overrides)

        assert secretsmanager_secret._secret_params_to_update(params, current, current_value) == expected

    def test_kms_key_update(self):
        params = default_params(kms_key_id="alias/new")
        current = make_secret(KmsKeyId="alias/old")
        current_value = {"SecretString": VALUE}

        result = secretsmanager_secret._secret_params_to_update(params, current, current_value, True)

        assert result == {"KmsKeyId": "alias/new"}


class TestKmsKeyNeedsUpdate:
    KEY_ARN = "arn:aws:kms:us-east-1:123456789012:key/1234abcd-12ab-34cd-56ef-1234567890ab"
    AWS_MANAGED_ARN = "arn:aws:kms:us-east-1:123456789012:key/aws-managed"
    ARNS = {
        "alias/mine": KEY_ARN,
        "1234abcd-12ab-34cd-56ef-1234567890ab": KEY_ARN,
        KEY_ARN: KEY_ARN,
        "alias/other": "arn:aws:kms:us-east-1:123456789012:key/other",
        "alias/aws/secretsmanager": AWS_MANAGED_ARN,
        AWS_MANAGED_ARN: AWS_MANAGED_ARN,
    }

    @pytest.mark.parametrize(
        ("desired", "current", "expected", "resolves"),
        [
            pytest.param(None, KEY_ARN, False, False, id="not_managed"),
            pytest.param(KEY_ARN, KEY_ARN, False, False, id="same_string"),
            pytest.param("alias/aws/secretsmanager", None, False, False, id="aws_managed_key_on_default_secret"),
            pytest.param("", "alias/aws/secretsmanager", False, False, id="empty_is_aws_managed_key"),
            pytest.param("alias/mine", KEY_ARN, False, True, id="alias_of_same_key"),
            pytest.param("1234abcd-12ab-34cd-56ef-1234567890ab", "alias/mine", False, True, id="key_id_of_same_key"),
            pytest.param(AWS_MANAGED_ARN, None, False, True, id="arn_of_aws_managed_key_on_default_secret"),
            pytest.param("alias/other", KEY_ARN, True, True, id="different_key"),
            pytest.param("alias/aws/secretsmanager", KEY_ARN, True, True, id="back_to_aws_managed_key"),
            pytest.param("alias/missing", KEY_ARN, True, True, id="desired_key_not_found"),
        ],
    )
    def test_needs_update(self, aws, desired, current, expected, resolves):
        module = make_module()
        aws.get_kms_key_arn.side_effect = lambda client, key_id: self.ARNS.get(key_id)

        assert secretsmanager_secret._kms_key_needs_update(module, desired, current) is expected

        assert aws.get_kms_key_arn.called is resolves
        if resolves:
            module.client.assert_called_once_with("kms")

    def test_unresolvable_keys_are_assumed_different(self, aws):
        module = make_module()
        aws.get_kms_key_arn.side_effect = AnsibleSecretsManagerError(message="Failed to describe KMS key alias/mine")

        assert secretsmanager_secret._kms_key_needs_update(module, "alias/mine", self.KEY_ARN) is True

        assert "assuming they differ" in module.warn.call_args.args[0]

    def test_overwrite_false_skips_kms_lookup(self, aws, client):
        module = make_module(overwrite=False, kms_key_id="alias/other")

        secretsmanager_secret._ensure_present(client, module, make_secret(KmsKeyId=self.KEY_ARN))

        aws.get_kms_key_arn.assert_not_called()


class TestRotation:
    @pytest.mark.parametrize(
        ("overrides", "current", "expected"),
        [
            pytest.param(dict(), make_secret(), False, id="never_configured"),
            pytest.param(dict(), make_secret(RotationEnabled=False), False, id="disabled"),
            pytest.param(dict(), make_secret(RotationEnabled=True), True, id="disable"),
            pytest.param(dict(rotation_lambda=LAMBDA_ARN), make_secret(), True, id="enable"),
            pytest.param(
                dict(rotation_lambda=LAMBDA_ARN),
                make_secret(
                    RotationEnabled=True,
                    RotationLambdaARN=LAMBDA_ARN,
                    RotationRules={"AutomaticallyAfterDays": 30, "ScheduleExpression": "rate(30 days)"},
                ),
                False,
                id="unchanged",
            ),
            pytest.param(
                dict(rotation_lambda=LAMBDA_ARN),
                make_secret(
                    RotationEnabled=True, RotationLambdaARN="other", RotationRules={"AutomaticallyAfterDays": 30}
                ),
                True,
                id="lambda_changed",
            ),
            pytest.param(
                dict(rotation_lambda=LAMBDA_ARN, rotation_interval=7),
                make_secret(
                    RotationEnabled=True, RotationLambdaARN=LAMBDA_ARN, RotationRules={"AutomaticallyAfterDays": 30}
                ),
                True,
                id="interval_changed",
            ),
        ],
    )
    def test_rotation_needs_update(self, overrides, current, expected):
        params = default_params(**overrides)

        assert secretsmanager_secret._rotation_needs_update(params, current) is expected

    @pytest.mark.parametrize(
        ("overrides", "secret", "expected"),
        [
            pytest.param(dict(), make_secret(), True, id="disabled"),
            pytest.param(dict(), make_secret(RotationEnabled=True), False, id="still_enabled"),
            pytest.param(
                dict(rotation_lambda=LAMBDA_ARN),
                make_secret(RotationEnabled=True, RotationLambdaARN=LAMBDA_ARN),
                True,
                id="enabled",
            ),
            pytest.param(dict(rotation_lambda=LAMBDA_ARN), make_secret(), False, id="not_yet_enabled"),
            pytest.param(
                dict(rotation_lambda=LAMBDA_ARN),
                make_secret(RotationEnabled=True, RotationLambdaARN="old"),
                False,
                id="old_lambda",
            ),
        ],
    )
    def test_rotation_visible(self, overrides, secret, expected):
        params = default_params(**overrides)

        assert secretsmanager_secret._rotation_visible(params, secret) is expected

    def test_apply_enables(self, aws, client):
        params = default_params(rotation_lambda=LAMBDA_ARN, rotation_interval=7)

        secretsmanager_secret._apply_rotation(client, params)

        aws.rotate_secret.assert_called_once_with(
            client, NAME, LAMBDA_ARN, {"AutomaticallyAfterDays": 7}, rotate_immediately=True
        )
        aws.cancel_rotate_secret.assert_not_called()

    @pytest.mark.parametrize(
        ("current", "rotate_immediately"),
        [
            pytest.param(make_secret(), True, id="enable"),
            pytest.param(make_secret(RotationEnabled=True, RotationLambdaARN="other"), True, id="new_function"),
            pytest.param(make_secret(RotationEnabled=False, RotationLambdaARN=LAMBDA_ARN), True, id="re_enable"),
            pytest.param(make_secret(RotationEnabled=True, RotationLambdaARN=LAMBDA_ARN), False, id="schedule_only"),
        ],
    )
    def test_apply_rotates_immediately_unless_only_the_schedule_changes(self, aws, client, current, rotate_immediately):
        params = default_params(rotation_lambda=LAMBDA_ARN, rotation_interval=7)

        secretsmanager_secret._apply_rotation(client, params, current)

        aws.rotate_secret.assert_called_once_with(
            client, NAME, LAMBDA_ARN, {"AutomaticallyAfterDays": 7}, rotate_immediately=rotate_immediately
        )

    def test_apply_cancels(self, aws, client):
        params = default_params()

        secretsmanager_secret._apply_rotation(client, params)

        aws.cancel_rotate_secret.assert_called_once_with(client, NAME)
        aws.rotate_secret.assert_not_called()


class TestResourcePolicyAction:
    @pytest.mark.parametrize(
        ("desired", "current", "expected"),
        [
            pytest.param(None, None, None, id="none"),
            pytest.param(None, POLICY, "delete", id="delete"),
            pytest.param(POLICY, None, "put", id="add"),
            pytest.param(POLICY, POLICY.replace(" ", ""), None, id="unchanged_whitespace"),
            pytest.param(POLICY, POLICY.replace("Allow", "Deny"), "put", id="changed"),
        ],
    )
    def test_action(self, desired, current, expected):
        assert secretsmanager_secret._resource_policy_action(desired, current) == expected


class TestTags:
    def test_tags_not_managed(self):
        params = default_params()
        current = make_secret(Tags=[{"Key": "a", "Value": "1"}])

        assert secretsmanager_secret._tags_to_update(params, current) == ({}, [])

    @pytest.mark.parametrize(
        ("purge_tags", "expected"),
        [
            pytest.param(True, ({"b": "2"}, ["a"]), id="purge"),
            pytest.param(False, ({"b": "2"}, []), id="no_purge"),
        ],
    )
    def test_tags_to_update(self, purge_tags, expected):
        params = default_params(tags={"b": "2"}, purge_tags=purge_tags)
        current = make_secret(Tags=[{"Key": "a", "Value": "1"}])

        assert secretsmanager_secret._tags_to_update(params, current) == expected

    def test_expected_tags(self):
        current = make_secret(Tags=[{"Key": "a", "Value": "1"}, {"Key": "b", "Value": "2"}])

        assert secretsmanager_secret._expected_tags(current, {"c": "3"}, ["a"]) == {"b": "2", "c": "3"}


class TestWaitForSecret:
    def test_returns_the_matching_response(self, aws, client):
        fresh = make_secret(Description="new")
        aws.describe_secret.side_effect = [None, make_secret(), fresh]

        with patch(f"{MOD}.time.sleep") as sleep:
            result = secretsmanager_secret._wait_for_secret(
                client, NAME, lambda secret: secret.get("Description") == "new", 60
            )

        assert result is fresh
        assert sleep.call_count == 2

    def test_timeout(self, aws, client):
        aws.describe_secret.return_value = make_secret()

        with patch(f"{MOD}.time.time", side_effect=[0, 100]):
            result = secretsmanager_secret._wait_for_secret(client, NAME, lambda secret: False, 60)

        assert result is None


class TestReplicaRegionsToUpdate:
    THREE_REGIONS = [
        {"region": "us-east-2", "kms_key_id": None},
        {"region": "us-west-1", "kms_key_id": None},
        {"region": "us-west-2", "kms_key_id": None},
    ]

    @pytest.mark.parametrize(
        ("desired", "current", "expected"),
        [
            pytest.param(None, make_secret(ReplicationStatus=[{"Region": "us-east-2"}]), ([], []), id="not_managed"),
            pytest.param(
                THREE_REGIONS,
                make_secret(
                    ReplicationStatus=[{"Region": "us-east-2"}, {"Region": "us-west-1"}, {"Region": "us-west-2"}]
                ),
                ([], []),
                id="three_regions_converged",
            ),
            pytest.param(
                THREE_REGIONS,
                make_secret(),
                ([{"Region": "us-east-2"}, {"Region": "us-west-1"}, {"Region": "us-west-2"}], []),
                id="three_regions_added",
            ),
            pytest.param(
                [{"region": "us-east-2", "kms_key_id": None}, {"region": "eu-west-1", "kms_key_id": "alias/k"}],
                make_secret(ReplicationStatus=[{"Region": "us-east-2"}, {"Region": "us-west-2"}]),
                ([{"Region": "eu-west-1", "KmsKeyId": "alias/k"}], ["us-west-2"]),
                id="add_and_remove",
            ),
            pytest.param(
                [],
                make_secret(ReplicationStatus=[{"Region": "us-west-2"}, {"Region": "us-east-2"}]),
                ([], ["us-east-2", "us-west-2"]),
                id="remove_all",
            ),
        ],
    )
    def test_regions_to_update(self, desired, current, expected):
        assert secretsmanager_secret._replica_regions_to_update(desired, current) == expected

    @pytest.mark.parametrize(
        ("desired", "secret", "expected"),
        [
            pytest.param(None, make_secret(ReplicationStatus=[{"Region": "us-east-2"}]), True, id="not_managed"),
            pytest.param(THREE_REGIONS, make_secret(), False, id="not_yet_visible"),
            pytest.param(
                THREE_REGIONS,
                make_secret(
                    ReplicationStatus=[{"Region": "us-east-2"}, {"Region": "us-west-1"}, {"Region": "us-west-2"}]
                ),
                True,
                id="visible",
            ),
            pytest.param([], make_secret(ReplicationStatus=[{"Region": "us-east-2"}]), False, id="removal_not_visible"),
            pytest.param([], make_secret(), True, id="removal_visible"),
        ],
    )
    def test_replicas_visible(self, desired, secret, expected):
        assert secretsmanager_secret._replicas_visible(desired, secret) is expected

    def test_update_waits_for_replica_removal(self, aws, client):
        module = make_module(replica=[])
        current = make_secret(ReplicationStatus=[{"Region": "us-east-2"}])
        aws.describe_secret.side_effect = [current, make_secret(ReplicationStatus=[])]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        aws.remove_regions_from_replication.assert_called_once_with(client, NAME, ["us-east-2"])
        assert aws.describe_secret.call_count == 2
        assert result["msg"] == "Secret updated (replicas)."
        assert result["secret"]["replication_status"] == []

    def test_create_waits_for_replicas(self, aws, client):
        module = make_module(replica=self.THREE_REGIONS)
        replicated = make_secret(
            ReplicationStatus=[{"Region": "us-east-2"}, {"Region": "us-west-1"}, {"Region": "us-west-2"}]
        )
        aws.describe_secret.side_effect = [make_secret(), replicated]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, None)

        assert len(result["secret"]["replication_status"]) == 3


class TestEnsureAbsent:
    def test_missing(self, aws, client):
        module = make_module(state="absent")

        result = secretsmanager_secret._ensure_absent(client, module, None)

        assert result == dict(changed=False, msg="Secret does not exist.", secret={})
        assert_no_writes(aws)

    def test_already_scheduled(self, aws, client):
        module = make_module(state="absent")
        current = make_secret(DeletedDate="2026-12-15")

        result = secretsmanager_secret._ensure_absent(client, module, current)

        assert result["changed"] is False
        assert result["msg"] == "Secret is already scheduled for deletion."
        assert result["secret"]["deleted_date"] == "2026-12-15"
        assert_no_writes(aws)

    @pytest.mark.parametrize("recovery_window", [0, 7])
    def test_check_mode(self, aws, client, recovery_window):
        module = make_module(check_mode=True, state="absent", recovery_window=recovery_window)

        result = secretsmanager_secret._ensure_absent(client, module, make_secret())

        assert result["changed"] is True
        assert result["msg"].startswith("Check mode: would have ")
        assert result["secret"]["arn"] == ARN
        assert_no_writes(aws)

    def test_scheduled_for_deletion(self, aws, client):
        module = make_module(state="absent", recovery_window=7)
        aws.delete_secret.return_value = {"ARN": ARN, "Name": NAME, "DeletionDate": "2026-12-22"}

        result = secretsmanager_secret._ensure_absent(client, module, make_secret())

        aws.delete_secret.assert_called_once_with(client, NAME, 7)
        aws.wait_for_secret_deleted.assert_not_called()
        assert result["changed"] is True
        assert result["msg"] == "Secret scheduled for deletion in 7 days."
        assert result["secret"]["deleted_date"] == "2026-12-22"

    @pytest.mark.parametrize(
        "current",
        [
            pytest.param(make_secret(), id="existing"),
            pytest.param(make_secret(DeletedDate="2026-12-15"), id="already_scheduled"),
        ],
    )
    def test_force_delete_waits(self, aws, client, current):
        module = make_module(state="absent", recovery_window=0)
        aws.delete_secret.return_value = {"ARN": ARN, "Name": NAME, "DeletionDate": "2026-12-15"}

        result = secretsmanager_secret._ensure_absent(client, module, current)

        aws.delete_secret.assert_called_once_with(client, NAME, 0)
        aws.wait_for_secret_deleted.assert_called_once_with(client, NAME, 60)
        assert result == dict(changed=True, msg="Secret deleted.", secret={})

    def test_deleted_concurrently(self, aws, client):
        module = make_module(state="absent", recovery_window=7)
        aws.delete_secret.return_value = False

        result = secretsmanager_secret._ensure_absent(client, module, make_secret())

        assert result == dict(changed=False, msg="Secret does not exist.", secret={})


class TestCreate:
    def test_check_mode(self, aws, client):
        module = make_module(check_mode=True)

        result = secretsmanager_secret._ensure_present(client, module, None)

        assert result == dict(changed=True, msg="Check mode: would have created secret.", secret={})
        assert_no_writes(aws)

    def test_create(self, aws, client):
        module = make_module(description="desc")

        result = secretsmanager_secret._ensure_present(client, module, None)

        aws.create_secret.assert_called_once_with(client, NAME, Description="desc", SecretString=VALUE)
        aws.put_resource_policy.assert_not_called()
        aws.rotate_secret.assert_not_called()
        assert result["changed"] is True
        assert result["msg"] == "Secret created."
        assert result["secret"]["arn"] == ARN

    def test_create_with_policy_and_rotation(self, aws, client):
        module = make_module(resource_policy=POLICY, rotation_lambda=LAMBDA_ARN)
        rotating = make_secret(RotationEnabled=True, RotationLambdaARN=LAMBDA_ARN)
        aws.describe_secret.side_effect = [None, make_secret(), rotating]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, None)

        aws.put_resource_policy.assert_called_once_with(client, NAME, POLICY)
        aws.rotate_secret.assert_called_once_with(
            client, NAME, LAMBDA_ARN, {"AutomaticallyAfterDays": 30}, rotate_immediately=True
        )
        assert result["secret"]["rotation_enabled"] is True

    def test_create_timeout(self, aws, client):
        module = make_module()

        with patch(f"{MOD}._wait_for_secret", return_value=None):
            with pytest.raises(AnsibleFailJson):
                secretsmanager_secret._ensure_present(client, module, None)

        assert "new secret" in module.fail_json.call_args.kwargs["msg"]


class TestUpdate:
    def test_unchanged(self, aws, client):
        module = make_module()

        result = secretsmanager_secret._ensure_present(client, module, make_secret())

        aws.get_secret_value.assert_called_once_with(client, NAME)
        assert result["changed"] is False
        assert result["msg"] == "Secret already matches the desired state."
        assert result["secret"]["arn"] == ARN
        assert_no_writes(aws)

    def test_omitted_description_and_kms_unchanged(self, aws, client):
        module = make_module()
        current = make_secret(Description="existing", KmsKeyId="alias/existing")

        result = secretsmanager_secret._ensure_present(client, module, current)

        assert result["changed"] is False
        assert_no_writes(aws)

    def test_overwrite_false_does_not_read_value(self, aws, client):
        module = make_module(overwrite=False, secret="other")

        result = secretsmanager_secret._ensure_present(client, module, make_secret())

        aws.get_secret_value.assert_not_called()
        assert result["changed"] is False

    def test_check_mode(self, aws, client):
        module = make_module(check_mode=True, description="new", rotation_lambda=LAMBDA_ARN, tags={"a": "1"})

        result = secretsmanager_secret._ensure_present(client, module, make_secret())

        assert result["changed"] is True
        assert result["msg"] == "Check mode: would have updated secret (description, rotation, tags)."
        assert result["secret"]["arn"] == ARN
        assert_no_writes(aws)

    def test_restore_check_mode(self, aws, client):
        module = make_module(check_mode=True)
        current = make_secret(DeletedDate="2026-12-15")

        result = secretsmanager_secret._ensure_present(client, module, current)

        assert result["changed"] is True
        assert result["msg"] == "Check mode: would have restored secret."
        aws.get_secret_value.assert_not_called()
        assert_no_writes(aws)

    def test_restore(self, aws, client):
        module = make_module()
        current = make_secret(DeletedDate="2026-12-15")
        # The restore poll sees the secret restored, then a stale read shows it deleted again
        aws.describe_secret.side_effect = [current, make_secret(), current, make_secret()]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        aws.restore_secret.assert_called_once_with(client, NAME)
        aws.get_restored_secret_value.assert_called_once_with(client, NAME)
        aws.get_restored_resource_policy.assert_called_once_with(client, NAME)
        aws.get_secret_value.assert_not_called()
        aws.get_resource_policy.assert_not_called()
        assert aws.describe_secret.call_count == 4
        assert result["changed"] is True
        assert result["msg"] == "Secret updated (restored)."
        assert "deleted_date" not in result["secret"]

    def test_restore_timeout(self, aws, client):
        module = make_module()
        current = make_secret(DeletedDate="2026-12-15")

        with patch(f"{MOD}._wait_for_secret", return_value=None):
            with pytest.raises(AnsibleFailJson):
                secretsmanager_secret._ensure_present(client, module, current)

        aws.get_restored_secret_value.assert_not_called()
        assert "restore" in module.fail_json.call_args.kwargs["msg"]

    def test_update_everything(self, aws, client):
        module = make_module(
            description="new",
            kms_key_id="alias/new",
            secret="new-value",
            rotation_lambda=LAMBDA_ARN,
            resource_policy=POLICY,
            tags={"b": "2"},
            replica=[{"region": "eu-west-1", "kms_key_id": None}],
        )
        current = make_secret(
            Description="old",
            KmsKeyId="alias/old",
            Tags=[{"Key": "a", "Value": "1"}],
            ReplicationStatus=[{"Region": "us-east-2"}],
        )

        stale = make_secret(Description="old", Tags=[{"Key": "a", "Value": "1"}])
        fresh = make_secret(
            Description="new",
            KmsKeyId="alias/new",
            Tags=[{"Key": "b", "Value": "2"}],
            RotationEnabled=True,
            RotationLambdaARN=LAMBDA_ARN,
            ReplicationStatus=[{"Region": "eu-west-1"}],
        )
        aws.describe_secret.side_effect = [stale, fresh]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        aws.update_secret.assert_called_once_with(
            client, NAME, Description="new", KmsKeyId="alias/new", SecretString="new-value"
        )
        aws.rotate_secret.assert_called_once_with(
            client, NAME, LAMBDA_ARN, {"AutomaticallyAfterDays": 30}, rotate_immediately=True
        )
        aws.put_resource_policy.assert_called_once_with(client, NAME, POLICY)
        aws.tag_secret.assert_called_once_with(client, NAME, {"b": "2"})
        aws.untag_secret.assert_called_once_with(client, NAME, ["a"])
        aws.replicate_secret_to_regions.assert_called_once_with(client, NAME, [{"Region": "eu-west-1"}])
        aws.remove_regions_from_replication.assert_called_once_with(client, NAME, ["us-east-2"])
        assert aws.describe_secret.call_count == 2
        assert result["changed"] is True
        assert result["msg"] == (
            "Secret updated (description, KMS key, value, rotation, resource policy, tags, replicas)."
        )
        assert result["secret"]["description"] == "new"
        assert result["secret"]["tags_dict"] == {"b": "2"}

    def test_disable_rotation_and_delete_policy(self, aws, client):
        module = make_module()
        aws.get_resource_policy.return_value = POLICY
        current = make_secret(RotationEnabled=True)
        aws.describe_secret.side_effect = [current, make_secret(RotationEnabled=False)]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        assert result["secret"]["rotation_enabled"] is False
        aws.cancel_rotate_secret.assert_called_once_with(client, NAME)
        aws.delete_resource_policy.assert_called_once_with(client, NAME)
        aws.put_resource_policy.assert_not_called()

    def test_polls_until_tags_are_visible(self, aws, client):
        module = make_module(description="new", tags={"b": "2"})
        current = make_secret(Description="old", Tags=[{"Key": "a", "Value": "1"}])
        tags_stale = make_secret(Description="new", Tags=[{"Key": "a", "Value": "1"}])
        fresh = make_secret(Description="new", Tags=[{"Key": "b", "Value": "2"}])
        aws.describe_secret.side_effect = [tags_stale, fresh]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        assert aws.describe_secret.call_count == 2
        assert result["secret"]["tags_dict"] == {"b": "2"}

    def test_polls_until_kms_key_is_visible(self, aws, client):
        module = make_module(kms_key_id="alias/new")
        current = make_secret()
        aws.describe_secret.side_effect = [make_secret(), make_secret(KmsKeyId="alias/new")]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_present(client, module, current)

        aws.update_secret.assert_called_once_with(client, NAME, KmsKeyId="alias/new")
        assert aws.describe_secret.call_count == 2
        assert result["secret"]["kms_key_id"] == "alias/new"

    def test_value_update_does_not_poll(self, aws, client):
        module = make_module(secret="new-value")

        with patch(f"{MOD}._wait_for_secret") as wait_for_secret:
            result = secretsmanager_secret._ensure_present(client, module, make_secret(Description="kept"))

        aws.update_secret.assert_called_once_with(client, NAME, SecretString="new-value")
        wait_for_secret.assert_not_called()
        aws.describe_secret.assert_called_once_with(client, NAME)
        assert result["secret"]["description"] == "described"

    def test_tag_wait_timeout(self, aws, client):
        module = make_module(tags={"a": "1"})

        with patch(f"{MOD}._wait_for_secret", return_value=None):
            with pytest.raises(AnsibleFailJson):
                secretsmanager_secret._ensure_present(client, module, make_secret())

        assert "Timeout" in module.fail_json.call_args.kwargs["msg"]


class TestReplicationAction:
    REPLICATED = make_secret(
        PrimaryRegion="us-east-1",
        ReplicationStatus=[{"Region": "us-west-2"}, {"Region": "eu-west-1"}],
    )

    def test_missing_secret(self, aws, client):
        module = make_module(replication_action="promote_replica", target_region="us-west-2")

        with pytest.raises(AnsibleFailJson):
            secretsmanager_secret._ensure_replication_action(client, module, None)

        assert "does not exist" in module.fail_json.call_args.kwargs["msg"]

    def test_replica_secret(self, aws, client):
        module = make_module(replication_action="promote_replica", target_region="us-west-2")
        current = make_secret(PrimaryRegion="us-west-2")

        with pytest.raises(AnsibleFailJson):
            secretsmanager_secret._ensure_replication_action(client, module, current)

        assert "primary region" in module.fail_json.call_args.kwargs["msg"]

    @pytest.mark.parametrize(
        ("overrides", "msg"),
        [
            pytest.param(
                dict(replication_action="promote_replica", target_region="ap-south-1"),
                "No replica exists in region ap-south-1.",
                id="promote",
            ),
            pytest.param(
                dict(replication_action="remove_regions", remove_replica_regions=["ap-south-1"]),
                "No replicas exist in the specified regions.",
                id="remove",
            ),
        ],
    )
    def test_idempotent(self, aws, client, overrides, msg):
        module = make_module(**overrides)

        result = secretsmanager_secret._ensure_replication_action(client, module, self.REPLICATED)

        assert result["changed"] is False
        assert result["msg"] == msg
        assert result["secret"]["arn"] == ARN
        assert_no_writes(aws)

    @pytest.mark.parametrize(
        ("overrides", "msg"),
        [
            pytest.param(
                dict(replication_action="promote_replica", target_region="us-west-2"),
                "Check mode: would have promoted the replica in region us-west-2.",
                id="promote",
            ),
            pytest.param(
                dict(replication_action="remove_regions", remove_replica_regions=["us-west-2", "ap-south-1"]),
                "Check mode: would have removed replication to us-west-2.",
                id="remove",
            ),
        ],
    )
    def test_check_mode(self, aws, client, overrides, msg):
        module = make_module(check_mode=True, **overrides)

        result = secretsmanager_secret._ensure_replication_action(client, module, self.REPLICATED)

        assert result["changed"] is True
        assert result["msg"] == msg
        assert_no_writes(aws)

    def test_promote(self, aws, client):
        module = make_module(replication_action="promote_replica", target_region="us-west-2")
        regional_client = module.client.return_value
        promoted = make_secret(ReplicationStatus=[{"Region": "eu-west-1"}])
        aws.describe_secret.side_effect = [self.REPLICATED, promoted]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_replication_action(client, module, self.REPLICATED)

        module.client.assert_called_once_with("secretsmanager", region="us-west-2")
        aws.stop_replication_to_replica.assert_called_once_with(regional_client, NAME)
        assert result["changed"] is True
        assert result["msg"] == "Promoted the replica in region us-west-2 to a standalone secret."
        assert result["secret"]["replication_status"] == [{"region": "eu-west-1"}]

    def test_remove(self, aws, client):
        module = make_module(replication_action="remove_regions", remove_replica_regions=["eu-west-1", "ap-south-1"])
        removed = make_secret(ReplicationStatus=[{"Region": "us-west-2"}])
        aws.describe_secret.side_effect = [self.REPLICATED, removed]

        with patch(f"{MOD}.time.sleep"):
            result = secretsmanager_secret._ensure_replication_action(client, module, self.REPLICATED)

        aws.remove_regions_from_replication.assert_called_once_with(client, NAME, ["eu-west-1"])
        assert result["changed"] is True
        assert result["msg"] == "Removed replication to eu-west-1."
        assert result["secret"]["replication_status"] == [{"region": "us-west-2"}]

    def test_removal_timeout(self, aws, client):
        module = make_module(replication_action="remove_regions", remove_replica_regions=["eu-west-1"])

        with patch(f"{MOD}._wait_for_secret", return_value=None):
            with pytest.raises(AnsibleFailJson):
                secretsmanager_secret._ensure_replication_action(client, module, self.REPLICATED)

        assert "Timeout waiting for replica removal in eu-west-1" in module.fail_json.call_args.kwargs["msg"]


class TestValidateParams:
    @pytest.mark.parametrize(
        ("overrides", "msg"),
        [
            pytest.param(
                dict(state="absent", replication_action="promote_replica", target_region="us-west-2"),
                "mutually exclusive",
                id="absent_with_action",
            ),
            pytest.param(dict(target_region="us-west-2"), "target_region can only be used", id="stray_target_region"),
            pytest.param(
                dict(replication_action="promote_replica", target_region="us-west-2", remove_replica_regions=["a"]),
                "remove_replica_regions can only be used",
                id="stray_remove_regions",
            ),
            pytest.param(dict(resource_policy="{not json"), "Failed to parse resource policy", id="invalid_policy"),
        ],
    )
    def test_invalid(self, overrides, msg):
        module = make_module(**overrides)

        with pytest.raises(AnsibleFailJson):
            secretsmanager_secret._validate_params(module)

        assert msg in module.fail_json.call_args.kwargs["msg"]

    @pytest.mark.parametrize(
        "overrides",
        [
            pytest.param(dict(resource_policy=POLICY), id="valid_policy"),
            pytest.param(dict(state="absent", resource_policy="{not json"), id="policy_ignored_when_absent"),
            pytest.param(
                dict(replication_action="remove_regions", remove_replica_regions=["us-west-2"]), id="remove_regions"
            ),
        ],
    )
    def test_valid(self, overrides):
        module = make_module(**overrides)

        secretsmanager_secret._validate_params(module)

        module.fail_json.assert_not_called()


class TestClient:
    def test_connection_error(self):
        module = make_module()
        module.client.side_effect = botocore.exceptions.NoRegionError()

        with pytest.raises(AnsibleFailJson):
            secretsmanager_secret._client(module)

        assert module.fail_json_aws.call_args.kwargs["msg"] == "Failed to connect to AWS."

    def test_regional_client(self):
        module = make_module()

        assert secretsmanager_secret._client(module, region="us-west-2") is module.client.return_value
        assert module.client.call_args == call("secretsmanager", region="us-west-2")


class TestMain:
    @pytest.mark.parametrize(
        ("overrides", "entry_point"),
        [
            pytest.param(dict(state="absent"), "_ensure_absent", id="absent"),
            pytest.param(dict(), "_ensure_present", id="present"),
            pytest.param(
                dict(replication_action="promote_replica", target_region="us-west-2"),
                "_ensure_replication_action",
                id="replication_action",
            ),
        ],
    )
    def test_dispatch(self, aws, overrides, entry_point):
        module = make_module(**overrides)
        expected = dict(changed=False, msg="msg", secret={})

        with patch(f"{MOD}.AnsibleAWSModule", return_value=module), patch(
            f"{MOD}.{entry_point}", return_value=expected
        ) as handler:
            secretsmanager_secret.main()

        handler.assert_called_once_with(module.client.return_value, module, aws.describe_secret.return_value)
        module.exit_json.assert_called_once_with(**expected)

    def test_aws_error(self, aws):
        module = make_module()
        error = AnsibleSecretsManagerError(message="Failed to describe secret")
        aws.describe_secret.side_effect = error

        with patch(f"{MOD}.AnsibleAWSModule", return_value=module):
            with pytest.raises(AnsibleFailJson):
                secretsmanager_secret.main()

        module.fail_json_aws_error.assert_called_once_with(error)
        module.exit_json.assert_not_called()
