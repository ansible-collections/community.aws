# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

import datetime
from contextlib import ExitStack
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    import botocore
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils.ssm import AnsibleSSMError
from ansible_collections.community.aws.plugins.modules import ssm_parameter

MOD = "ansible_collections.community.aws.plugins.modules.ssm_parameter"

NAME = "/test/parameter"
VALUE = "A simple VALue"
ARN = "arn:aws:ssm:us-east-1:123456789012:parameter/test/parameter"
KEY_ARN = "arn:aws:kms:us-east-1:123456789012:key/1234abcd-12ab-34cd-56ef-1234567890ab"

WRAPPERS = [
    "create_parameter",
    "create_parameter_tags",
    "delete_parameter",
    "delete_parameter_tags",
    "describe_parameter",
    "get_kms_key_arn",
    "get_parameter",
    "list_parameter_tags",
    "update_parameter",
    "wait_for_parameter_deleted",
    "wait_for_parameter_exists",
    "wait_for_parameter_version",
]
WRITES = [
    "create_parameter",
    "create_parameter_tags",
    "delete_parameter",
    "delete_parameter_tags",
    "update_parameter",
]


class AnsibleFailJson(Exception):
    """Raised by the mocked module.fail_json to halt execution like the real one does"""


def default_params(**overrides):
    params = dict(
        name=NAME,
        description=None,
        value=VALUE,
        mask_value=True,
        state="present",
        string_type="String",
        decryption=None,
        key_id=None,
        overwrite_value="changed",
        tier=None,
        tags=None,
        purge_tags=True,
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


def make_parameter(**overrides):
    parameter = {
        "Name": NAME,
        "ARN": ARN,
        "Type": "String",
        "Description": "A description",
        "Tier": "Standard",
        "Version": 3,
        "DataType": "text",
        "Policies": [],
        "LastModifiedDate": datetime.datetime(2026, 12, 16, 10, 0, 0),
    }
    parameter.update(overrides)
    return parameter


def assert_no_writes(aws):
    for name in WRITES:
        getattr(aws, name).assert_not_called()


@pytest.fixture(name="aws")
def fixture_aws():
    with ExitStack() as stack:
        mocks = {name: stack.enter_context(patch(f"{MOD}.{name}")) for name in WRAPPERS}
        aws = MagicMock(**mocks)
        aws.list_parameter_tags.return_value = {}
        aws.get_parameter.return_value = {"Name": NAME, "Value": VALUE}
        aws.update_parameter.return_value = {"Version": 4, "Tier": "Standard"}
        aws.delete_parameter.return_value = True
        aws.describe_parameter.return_value = make_parameter()
        yield aws


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestValueIsSecret:
    @pytest.mark.parametrize(
        ("raw_params", "expected"),
        [
            pytest.param(None, True, id="no-params"),
            pytest.param({}, True, id="default"),
            pytest.param({"mask_value": True}, True, id="mask-true"),
            pytest.param({"mask_value": False}, False, id="mask-false"),
            pytest.param({"mask_value": "no"}, False, id="mask-string-no"),
            pytest.param({"mask_value": "false"}, False, id="mask-string-false"),
            pytest.param({"mask_value": False, "string_type": "StringList"}, False, id="stringlist-unmasked"),
            pytest.param({"mask_value": False, "string_type": "SecureString"}, True, id="securestring"),
            pytest.param({"mask_value": False, "type": "SecureString"}, True, id="securestring-alias"),
            pytest.param({"mask_value": "maybe"}, True, id="invalid-stays-masked"),
            pytest.param({"mask_value": None}, True, id="null-stays-masked"),
        ],
    )
    def test_value_is_secret(self, raw_params, expected):
        assert ssm_parameter._value_is_secret(raw_params) is expected

    @pytest.mark.parametrize(
        ("raw_params", "no_log"),
        [
            pytest.param({}, True, id="masked"),
            pytest.param({"mask_value": False}, False, id="unmasked"),
        ],
    )
    def test_argument_spec(self, raw_params, no_log):
        assert ssm_parameter._argument_spec(raw_params)["value"]["no_log"] is no_log


class TestFormatParameter:
    def test_missing(self):
        assert ssm_parameter._format_parameter(None, {}) == {}

    def test_converts_keys_but_not_tags(self):
        parameter = make_parameter(KeyId="alias/aws/ssm", AllowedPattern="^.*$")

        result = ssm_parameter._format_parameter(parameter, {"CamelTag": "Value"})

        assert result["arn"] == ARN
        assert result["key_id"] == "alias/aws/ssm"
        assert result["allowed_pattern"] == "^.*$"
        assert result["data_type"] == "text"
        assert result["tags"] == {"CamelTag": "Value"}

    def test_describe_missing_skips_tags(self, aws, client):
        aws.describe_parameter.return_value = None

        assert ssm_parameter._describe(client, NAME) == {}
        aws.list_parameter_tags.assert_not_called()


class TestKmsKeyNeedsUpdate:
    @pytest.mark.parametrize(
        ("desired", "current"),
        [
            pytest.param(None, "alias/other", id="not-set"),
            pytest.param("alias/mine", "alias/mine", id="same-string"),
            pytest.param("alias/aws/ssm", None, id="aws-managed-implicit"),
            pytest.param("", "alias/aws/ssm", id="aws-managed-empty"),
        ],
    )
    def test_no_lookup_needed(self, aws, desired, current):
        module = make_module()

        assert ssm_parameter._kms_key_needs_update(module, desired, current) is False
        aws.get_kms_key_arn.assert_not_called()

    def test_same_key_other_form(self, aws):
        module = make_module()
        aws.get_kms_key_arn.return_value = KEY_ARN

        assert ssm_parameter._kms_key_needs_update(module, KEY_ARN, "alias/mine") is False

    def test_different_keys(self, aws):
        module = make_module()
        aws.get_kms_key_arn.side_effect = [KEY_ARN, "arn:aws:kms:us-east-1:123456789012:key/other"]

        assert ssm_parameter._kms_key_needs_update(module, KEY_ARN, "alias/mine") is True

    def test_current_aws_managed_resolved(self, aws):
        module = make_module()
        aws.get_kms_key_arn.side_effect = [KEY_ARN, KEY_ARN]

        assert ssm_parameter._kms_key_needs_update(module, "alias/mine", None) is False
        assert aws.get_kms_key_arn.call_args_list[1].args[1] == "alias/aws/ssm"

    def test_desired_key_missing(self, aws):
        module = make_module()
        aws.get_kms_key_arn.side_effect = [None, KEY_ARN]

        assert ssm_parameter._kms_key_needs_update(module, "alias/missing", "alias/mine") is True

    def test_lookup_error_warns(self, aws):
        module = make_module()
        aws.get_kms_key_arn.side_effect = AnsibleSSMError(message="denied")

        assert ssm_parameter._kms_key_needs_update(module, "alias/a", "alias/b") is True
        module.warn.assert_called_once()


class TestCreate:
    def test_value_required(self, aws, client):
        module = make_module(value=None)

        with pytest.raises(AnsibleFailJson):
            ssm_parameter._create(client, module)
        assert "value is required" in module.fail_json.call_args.kwargs["msg"]
        assert_no_writes(aws)

    def test_check_mode(self, aws, client):
        module = make_module(check_mode=True)

        result = ssm_parameter._create(client, module)

        assert result == dict(changed=True, msg="Check mode: would have created parameter.", parameter_metadata={})
        assert_no_writes(aws)

    def test_defaults(self, aws, client):
        module = make_module()

        result = ssm_parameter._create(client, module)

        aws.create_parameter.assert_called_once_with(client, NAME, Value=VALUE, Type="String", Tier="Standard")
        aws.wait_for_parameter_exists.assert_called_once_with(client, NAME)
        assert result["changed"] is True
        assert result["msg"] == "Parameter created."
        assert result["parameter_metadata"]["name"] == NAME

    def test_all_options(self, aws, client):
        module = make_module(
            description="desc",
            string_type="SecureString",
            key_id="alias/mine",
            tier="Advanced",
            tags={"Env": "dev"},
        )

        ssm_parameter._create(client, module)

        aws.create_parameter.assert_called_once_with(
            client,
            NAME,
            Value=VALUE,
            Type="SecureString",
            Tier="Advanced",
            Description="desc",
            KeyId="alias/mine",
            Tags=[{"Key": "Env", "Value": "dev"}],
        )

    def test_securestring_default_key_and_empty_description(self, aws, client):
        module = make_module(string_type="SecureString", description="")

        ssm_parameter._create(client, module)

        kwargs = aws.create_parameter.call_args.kwargs
        assert kwargs["KeyId"] == "alias/aws/ssm"
        assert "Description" not in kwargs


class TestUpdate:
    def test_unchanged_with_optional_fields_omitted(self, aws, client):
        module = make_module(value=None)
        current = make_parameter(Tier="Advanced", Description="kept")

        result = ssm_parameter._update(client, module, current)

        assert result["changed"] is False
        assert result["msg"] == "Parameter is up to date."
        assert result["parameter_metadata"]["description"] == "kept"
        aws.get_parameter.assert_not_called()
        assert_no_writes(aws)

    def test_unchanged_same_value(self, aws, client):
        module = make_module(description="A description", tier="Standard")

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["changed"] is False
        aws.get_parameter.assert_called_once_with(client, NAME)
        assert_no_writes(aws)

    @pytest.mark.parametrize(
        ("overrides", "change"),
        [
            pytest.param({"value": "new"}, "value", id="value"),
            pytest.param({"string_type": "StringList"}, "type", id="type"),
            pytest.param({"description": "new"}, "description", id="description"),
            pytest.param({"description": ""}, "description", id="clear-description"),
            pytest.param({"tier": "Advanced"}, "tier", id="tier"),
            pytest.param({"overwrite_value": "always"}, "overwrite_value=always", id="always"),
            pytest.param({"tags": {"Env": "dev"}}, "tags", id="tags"),
        ],
    )
    def test_check_mode(self, aws, client, overrides, change):
        module = make_module(check_mode=True, **overrides)

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["changed"] is True
        assert result["msg"] == f"Check mode: would have updated parameter ({change})."
        assert result["parameter_metadata"]["name"] == NAME
        assert_no_writes(aws)

    def test_value_change_keeps_unset_properties(self, aws, client):
        module = make_module(value="new", string_type="SecureString")
        current = make_parameter(
            Type="SecureString", Tier="Advanced", KeyId="alias/mine", DataType="aws:ec2:image", AllowedPattern="^a"
        )

        result = ssm_parameter._update(client, module, current)

        aws.update_parameter.assert_called_once_with(
            client,
            NAME,
            Value="new",
            Type="SecureString",
            Tier="Advanced",
            Description="A description",
            KeyId="alias/mine",
            AllowedPattern="^a",
            DataType="aws:ec2:image",
        )
        aws.wait_for_parameter_version.assert_called_once_with(client, NAME, 4)
        assert result["changed"] is True
        assert result["msg"] == "Parameter updated (value)."

    def test_description_change_reuses_stored_value(self, aws, client):
        module = make_module(value=None, description="")
        aws.get_parameter.return_value = {"Name": NAME, "Value": "stored"}

        ssm_parameter._update(client, module, make_parameter())

        kwargs = aws.update_parameter.call_args.kwargs
        assert kwargs["Value"] == "stored"
        assert kwargs["Description"] == ""

    def test_no_description_not_sent(self, aws, client):
        module = make_module(value="new")
        current = make_parameter()
        del current["Description"]

        ssm_parameter._update(client, module, current)

        assert "Description" not in aws.update_parameter.call_args.kwargs

    def test_key_change(self, aws, client):
        module = make_module(value=VALUE, string_type="SecureString", key_id=KEY_ARN)
        aws.get_kms_key_arn.side_effect = [KEY_ARN, "arn:aws:kms:us-east-1:123456789012:key/other"]

        result = ssm_parameter._update(client, module, make_parameter(Type="SecureString", KeyId="alias/aws/ssm"))

        assert result["msg"] == "Parameter updated (key_id)."
        assert aws.update_parameter.call_args.kwargs["KeyId"] == KEY_ARN

    def test_key_not_compared_on_type_change(self, aws, client):
        module = make_module(string_type="SecureString", key_id="alias/mine")

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["msg"] == "Parameter updated (type)."
        aws.get_kms_key_arn.assert_not_called()

    def test_advanced_to_standard_fails(self, aws, client):
        module = make_module(tier="Standard")
        current = make_parameter(Tier="Advanced")

        with pytest.raises(AnsibleFailJson):
            ssm_parameter._update(client, module, current)
        assert "cannot be moved back to the Standard tier" in module.fail_json.call_args.kwargs["msg"]
        assert_no_writes(aws)

    def test_intelligent_tiering_not_compared(self, aws, client):
        module = make_module(tier="Intelligent-Tiering")

        result = ssm_parameter._update(client, module, make_parameter(Tier="Advanced"))

        assert result["changed"] is False

    def test_intelligent_tiering_sent_with_other_change(self, aws, client):
        module = make_module(value="new", tier="Intelligent-Tiering")

        ssm_parameter._update(client, module, make_parameter())

        assert aws.update_parameter.call_args.kwargs["Tier"] == "Intelligent-Tiering"

    def test_always_overwrites(self, aws, client):
        module = make_module(overwrite_value="always")

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["changed"] is True
        aws.update_parameter.assert_called_once()

    def test_never_skips_parameter_but_applies_tags(self, aws, client):
        module = make_module(value="new", description="new", overwrite_value="never", tags={"Env": "dev"})
        aws.list_parameter_tags.return_value = {"Old": "tag"}

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["msg"] == "Parameter updated (tags)."
        aws.get_parameter.assert_not_called()
        aws.update_parameter.assert_not_called()
        aws.create_parameter_tags.assert_called_once_with(client, NAME, {"Env": "dev"})
        aws.delete_parameter_tags.assert_called_once_with(client, NAME, ["Old"])

    def test_tags_purge_false(self, aws, client):
        module = make_module(tags={"Env": "dev"}, purge_tags=False)
        aws.list_parameter_tags.return_value = {"Old": "tag"}

        ssm_parameter._update(client, module, make_parameter())

        aws.create_parameter_tags.assert_called_once_with(client, NAME, {"Env": "dev"})
        aws.delete_parameter_tags.assert_not_called()

    def test_tags_unchanged(self, aws, client):
        module = make_module(tags={"Env": "dev"})
        aws.list_parameter_tags.return_value = {"Env": "dev"}

        result = ssm_parameter._update(client, module, make_parameter())

        assert result["changed"] is False
        assert result["parameter_metadata"]["tags"] == {"Env": "dev"}

    def test_stored_value_missing_counts_as_change(self, aws, client):
        module = make_module()
        aws.get_parameter.return_value = None

        with pytest.raises(AnsibleFailJson):
            ssm_parameter._update(client, module, make_parameter())
        assert "was deleted" in module.fail_json.call_args.kwargs["msg"]
        aws.update_parameter.assert_not_called()


class TestEnsure:
    def test_present_creates(self, aws, client):
        module = make_module(check_mode=True)

        result = ssm_parameter._ensure_present(client, module, None)

        assert result["msg"] == "Check mode: would have created parameter."

    def test_present_updates(self, aws, client):
        module = make_module(value=None)

        result = ssm_parameter._ensure_present(client, module, make_parameter())

        assert result["msg"] == "Parameter is up to date."

    def test_absent_missing(self, aws, client):
        module = make_module(state="absent")

        result = ssm_parameter._ensure_absent(client, module, None)

        assert result == dict(changed=False, msg="Parameter does not exist.", parameter_metadata={})
        assert_no_writes(aws)

    def test_absent_check_mode(self, aws, client):
        module = make_module(check_mode=True, state="absent")

        result = ssm_parameter._ensure_absent(client, module, make_parameter())

        assert result == dict(changed=True, msg="Check mode: would have deleted parameter.", parameter_metadata={})
        assert_no_writes(aws)

    def test_absent_deletes(self, aws, client):
        module = make_module(state="absent")

        result = ssm_parameter._ensure_absent(client, module, make_parameter())

        assert result == dict(changed=True, msg="Parameter deleted.", parameter_metadata={})
        aws.delete_parameter.assert_called_once_with(client, NAME)
        aws.wait_for_parameter_deleted.assert_called_once_with(client, NAME)

    def test_absent_deleted_concurrently(self, aws, client):
        module = make_module(state="absent")
        aws.delete_parameter.return_value = False

        result = ssm_parameter._ensure_absent(client, module, make_parameter())

        assert result == dict(changed=False, msg="Parameter does not exist.", parameter_metadata={})
        aws.wait_for_parameter_deleted.assert_not_called()


class TestClient:
    def test_connection_error(self):
        module = make_module()
        module.client.side_effect = botocore.exceptions.NoCredentialsError()

        with pytest.raises(AnsibleFailJson):
            ssm_parameter._client(module)
        assert module.fail_json_aws.call_args.kwargs["msg"] == "Failed to connect to AWS."


class TestMain:
    @pytest.fixture(name="module_class")
    def fixture_module_class(self):
        with patch(f"{MOD}.AnsibleAWSModule") as module_class, patch(
            f"{MOD}.basic._load_params", return_value={"mask_value": False}
        ):
            yield module_class

    @pytest.mark.parametrize(
        ("state", "current", "expected_msg"),
        [
            pytest.param("present", None, "Check mode: would have created parameter.", id="present"),
            pytest.param("absent", None, "Parameter does not exist.", id="absent"),
        ],
    )
    def test_dispatch(self, aws, module_class, state, current, expected_msg):
        module = make_module(check_mode=True, state=state)
        module_class.return_value = module
        aws.describe_parameter.return_value = current

        ssm_parameter.main()

        assert module_class.call_args.kwargs["argument_spec"]["value"]["no_log"] is False
        assert module_class.call_args.kwargs["supports_check_mode"] is True
        aws.describe_parameter.assert_called_once_with(module.client.return_value, NAME)
        module.exit_json.assert_called_once()
        assert module.exit_json.call_args.kwargs["msg"] == expected_msg

    def test_aws_error(self, aws, module_class):
        module = make_module()
        module_class.return_value = module
        error = AnsibleSSMError(message="Failed to describe parameter")
        aws.describe_parameter.side_effect = error

        with pytest.raises(AnsibleFailJson):
            ssm_parameter.main()
        module.fail_json_aws_error.assert_called_once_with(error)
        module.exit_json.assert_not_called()
