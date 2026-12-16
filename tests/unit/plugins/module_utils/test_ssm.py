# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    import boto3
    import botocore
    from botocore.stub import Stubber
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils import ssm
from ansible_collections.community.aws.plugins.module_utils._ssm import waiters

NAME = "/test/parameter"
FILTERS = [{"Key": "Name", "Values": [NAME]}]


def client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": "error"}}, "operation")


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


def paginated(client, parameters):
    client.get_paginator.return_value.paginate.return_value.build_full_result.return_value = {"Parameters": parameters}


class TestDescribeParameter:
    def test_found(self, client):
        paginated(client, [{"Name": NAME, "Version": 1}])

        assert ssm.describe_parameter(client, NAME) == {"Name": NAME, "Version": 1}
        client.get_paginator.assert_called_once_with("describe_parameters")
        client.get_paginator.return_value.paginate.assert_called_once_with(ParameterFilters=FILTERS)

    def test_missing_returns_none(self, client):
        paginated(client, [])

        assert ssm.describe_parameter(client, NAME) is None

    def test_error_raises(self, client):
        client.get_paginator.return_value.paginate.return_value.build_full_result.side_effect = client_error(
            "AccessDeniedException"
        )

        with pytest.raises(ssm.AnsibleSSMError, match=f"Failed to describe parameter {NAME}"):
            ssm.describe_parameter(client, NAME)


class TestGetParameter:
    def test_found(self, client):
        client.get_parameter.return_value = {"Parameter": {"Name": NAME, "Value": "v"}}

        assert ssm.get_parameter(client, NAME) == {"Name": NAME, "Value": "v"}
        client.get_parameter.assert_called_once_with(Name=NAME, WithDecryption=True)

    def test_missing_returns_none(self, client):
        client.get_parameter.side_effect = client_error("ParameterNotFound")

        assert ssm.get_parameter(client, NAME) is None

    def test_other_error_raises(self, client):
        client.get_parameter.side_effect = client_error("AccessDeniedException")

        with pytest.raises(ssm.AnsibleSSMError, match=f"Failed to get parameter {NAME}"):
            ssm.get_parameter(client, NAME)


class TestWrites:
    @pytest.mark.parametrize(
        ("wrapper", "overwrite"),
        [
            pytest.param(ssm.create_parameter, False, id="create"),
            pytest.param(ssm.update_parameter, True, id="update"),
        ],
    )
    def test_put_parameter(self, client, wrapper, overwrite):
        client.put_parameter.return_value = {"Version": 2}

        assert wrapper(client, NAME, Value="v", Type="String") == {"Version": 2}
        client.put_parameter.assert_called_once_with(Name=NAME, Overwrite=overwrite, Value="v", Type="String")

    @pytest.mark.parametrize(
        ("wrapper", "verb"),
        [
            pytest.param(ssm.create_parameter, "create", id="create"),
            pytest.param(ssm.update_parameter, "update", id="update"),
        ],
    )
    def test_put_parameter_error(self, client, wrapper, verb):
        client.put_parameter.side_effect = client_error("ParameterAlreadyExists")

        with pytest.raises(ssm.AnsibleSSMError, match=f"Failed to {verb} parameter {NAME}"):
            wrapper(client, NAME, Value="v")

    def test_delete(self, client):
        assert ssm.delete_parameter(client, NAME) is True
        client.delete_parameter.assert_called_once_with(Name=NAME)

    def test_delete_missing_returns_false(self, client):
        client.delete_parameter.side_effect = client_error("ParameterNotFound")

        assert ssm.delete_parameter(client, NAME) is False

    def test_delete_error_raises(self, client):
        client.delete_parameter.side_effect = client_error("AccessDeniedException")

        with pytest.raises(ssm.AnsibleSSMError, match=f"Failed to delete parameter {NAME}"):
            ssm.delete_parameter(client, NAME)


class TestTags:
    def test_list(self, client):
        client.list_tags_for_resource.return_value = {"TagList": [{"Key": "Env", "Value": "dev"}]}

        assert ssm.list_parameter_tags(client, NAME) == {"Env": "dev"}
        client.list_tags_for_resource.assert_called_once_with(ResourceType="Parameter", ResourceId=NAME)

    def test_create(self, client):
        ssm.create_parameter_tags(client, NAME, {"Env": "dev"})

        client.add_tags_to_resource.assert_called_once_with(
            ResourceType="Parameter", ResourceId=NAME, Tags=[{"Key": "Env", "Value": "dev"}]
        )

    def test_delete(self, client):
        ssm.delete_parameter_tags(client, NAME, ["Env"])

        client.remove_tags_from_resource.assert_called_once_with(
            ResourceType="Parameter", ResourceId=NAME, TagKeys=["Env"]
        )

    @pytest.mark.parametrize(
        ("wrapper", "client_method", "args", "message"),
        [
            pytest.param(ssm.list_parameter_tags, "list_tags_for_resource", (), "list tags of", id="list"),
            pytest.param(ssm.create_parameter_tags, "add_tags_to_resource", ({"a": "b"},), "add tags to", id="add"),
            pytest.param(
                ssm.delete_parameter_tags, "remove_tags_from_resource", (["a"],), "remove tags from", id="remove"
            ),
        ],
    )
    def test_error_raises(self, client, wrapper, client_method, args, message):
        getattr(client, client_method).side_effect = client_error("InvalidResourceId")

        with pytest.raises(ssm.AnsibleSSMError, match=f"Failed to {message} parameter {NAME}"):
            wrapper(client, NAME, *args)


class TestGetKmsKeyArn:
    def test_found(self, client):
        client.describe_key.return_value = {"KeyMetadata": {"Arn": "arn:aws:kms:us-east-1:123456789012:key/k"}}

        assert ssm.get_kms_key_arn(client, "alias/k") == "arn:aws:kms:us-east-1:123456789012:key/k"
        client.describe_key.assert_called_once_with(KeyId="alias/k")

    def test_missing_returns_none(self, client):
        client.describe_key.side_effect = client_error("NotFoundException")

        assert ssm.get_kms_key_arn(client, "alias/k") is None

    def test_error_raises(self, client):
        client.describe_key.side_effect = client_error("AccessDeniedException")

        with pytest.raises(ssm.AnsibleSSMError, match="Failed to describe KMS key alias/k"):
            ssm.get_kms_key_arn(client, "alias/k")


class TestWaitHelpers:
    @pytest.mark.parametrize(
        ("helper", "waiter_name"),
        [
            pytest.param(ssm.wait_for_parameter_exists, "parameter_exists", id="exists"),
            pytest.param(ssm.wait_for_parameter_deleted, "parameter_deleted", id="deleted"),
        ],
    )
    def test_static_waiters(self, client, helper, waiter_name):
        with patch.object(waiters.waiter_factory, "get_waiter") as get_waiter:
            helper(client, NAME)

        get_waiter.assert_called_once_with(client, waiter_name)
        get_waiter.return_value.wait.assert_called_once_with(ParameterFilters=FILTERS)

    def test_version_waiter(self, client):
        with patch.object(waiters, "get_parameter_version_waiter") as get_waiter:
            ssm.wait_for_parameter_version(client, NAME, 4)

        get_waiter.assert_called_once_with(client, 4)
        get_waiter.return_value.wait.assert_called_once_with(ParameterFilters=FILTERS)

    def test_timeout_raises(self, client):
        error = botocore.exceptions.WaiterError(
            name="parameter_exists", reason="Max attempts exceeded", last_response={}
        )
        with patch.object(waiters.waiter_factory, "get_waiter") as get_waiter:
            get_waiter.return_value.wait.side_effect = error
            with pytest.raises(ssm.AnsibleSSMError, match=f"Timeout trying to wait for parameter {NAME} to exist"):
                ssm.wait_for_parameter_exists(client, NAME)


@pytest.fixture(name="stubbed")
def fixture_stubbed():
    client = boto3.client("ssm", region_name="us-east-1", aws_access_key_id="a", aws_secret_access_key="b")
    with Stubber(client) as stubber:
        yield client, stubber


def describe_response(*versions):
    return {"Parameters": [{"Name": NAME, "Version": version} for version in versions]}


class TestWaiterModels:
    """Runs the waiter models against stubbed DescribeParameters responses, so the acceptors'
    JMESPath expressions are checked, not only their presence."""

    FAST = {"Delay": 0, "MaxAttempts": 3}

    def test_models(self):
        assert sorted(waiters.waiter_factory._model.waiter_names) == ["parameter_deleted", "parameter_exists"]
        factory = waiters.ParameterVersionWaiterFactory(7)
        assert factory._model.waiter_names == ["parameter_version"]
        argument = factory._waiter_model_data["parameter_version"]["acceptors"][0]["argument"]
        assert "Version >= `7`" in argument

    def test_exists_retries_until_found(self, stubbed):
        client, stubber = stubbed
        stubber.add_response("describe_parameters", describe_response())
        stubber.add_response("describe_parameters", describe_response(1))

        waiters.waiter_factory.get_waiter(client, "parameter_exists").wait(
            ParameterFilters=FILTERS, WaiterConfig=self.FAST
        )
        stubber.assert_no_pending_responses()

    def test_deleted_retries_until_gone(self, stubbed):
        client, stubber = stubbed
        stubber.add_response("describe_parameters", describe_response(1))
        stubber.add_response("describe_parameters", describe_response())

        waiters.waiter_factory.get_waiter(client, "parameter_deleted").wait(
            ParameterFilters=FILTERS, WaiterConfig=self.FAST
        )
        stubber.assert_no_pending_responses()

    def test_version_retries_until_reached(self, stubbed):
        client, stubber = stubbed
        stubber.add_response("describe_parameters", describe_response(2))
        stubber.add_response("describe_parameters", describe_response(3))

        waiters.get_parameter_version_waiter(client, 3).wait(ParameterFilters=FILTERS, WaiterConfig=self.FAST)
        stubber.assert_no_pending_responses()

    def test_version_times_out(self, stubbed):
        client, stubber = stubbed
        stubber.add_response("describe_parameters", describe_response(2))
        stubber.add_response("describe_parameters", describe_response(2))
        waiter = waiters.get_parameter_version_waiter(client, 3)

        with pytest.raises(botocore.exceptions.WaiterError):
            waiter.wait(ParameterFilters=FILTERS, WaiterConfig={"Delay": 0, "MaxAttempts": 2})
