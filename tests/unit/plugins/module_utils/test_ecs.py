# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock

import boto3
import botocore
import pytest
from botocore.stub import Stubber

from ansible_collections.community.aws.plugins.module_utils import ecs

NAME = "my-cluster"
ARN = "arn:aws:ecs:eu-west-1:123456789012:cluster/my-cluster"


def _client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": code}}, "operation")


def test_get_cluster_found_converts_tags():
    client = MagicMock()
    client.describe_clusters.return_value = {
        "clusters": [{"clusterName": NAME, "tags": [{"key": "Env", "value": "prod"}]}],
        "failures": [],
    }

    assert ecs.get_cluster(client, NAME) == {"clusterName": NAME, "tags": {"Env": "prod"}}
    client.describe_clusters.assert_called_once_with(clusters=[NAME], include=["TAGS"])


def test_get_cluster_without_tags():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [{"clusterName": NAME}], "failures": []}

    assert ecs.get_cluster(client, NAME)["tags"] == {}


def test_get_cluster_missing_failure():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [], "failures": [{"arn": ARN, "reason": "MISSING"}]}

    assert ecs.get_cluster(client, NAME) is None


def test_get_cluster_unknown_failure():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [], "failures": [{"arn": ARN, "reason": "OTHER"}]}

    with pytest.raises(ecs.AnsibleEcsError, match="Unknown problem describing cluster"):
        ecs.get_cluster(client, NAME)


def test_get_cluster_not_found_exception_returns_none():
    client = MagicMock()
    client.describe_clusters.side_effect = _client_error("ClusterNotFoundException")

    assert ecs.get_cluster(client, NAME) is None


def test_get_cluster_error():
    client = MagicMock()
    client.describe_clusters.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        ecs.get_cluster(client, NAME)


def test_create_cluster():
    client = MagicMock()
    client.create_cluster.return_value = {"cluster": {"clusterName": NAME}}

    assert ecs.create_cluster(client, clusterName=NAME) == {"clusterName": NAME}
    client.create_cluster.assert_called_once_with(clusterName=NAME)


def test_update_cluster_capacity_providers():
    client = MagicMock()
    client.put_cluster_capacity_providers.return_value = {"cluster": {"clusterName": NAME}}
    strategy = [{"capacityProvider": "FARGATE", "weight": 1, "base": 0}]

    assert ecs.update_cluster_capacity_providers(client, NAME, ["FARGATE"], strategy) == {"clusterName": NAME}
    client.put_cluster_capacity_providers.assert_called_once_with(
        cluster=NAME, capacityProviders=["FARGATE"], defaultCapacityProviderStrategy=strategy
    )


def test_delete_cluster():
    client = MagicMock()

    assert ecs.delete_cluster(client, NAME) is True
    client.delete_cluster.assert_called_once_with(cluster=NAME)


def test_delete_cluster_missing():
    client = MagicMock()
    client.delete_cluster.side_effect = _client_error("ClusterNotFoundException")

    assert ecs.delete_cluster(client, NAME) is False


def test_delete_cluster_with_services_fails():
    client = MagicMock()
    client.delete_cluster.side_effect = _client_error("ClusterContainsServicesException")

    with pytest.raises(ecs.AnsibleEcsError, match="delete cluster my-cluster"):
        ecs.delete_cluster(client, NAME)


def test_tag_and_untag_cluster():
    client = MagicMock()

    ecs.tag_cluster(client, ARN, {"Env": "prod"})
    ecs.untag_cluster(client, ARN, ["Team"])

    client.tag_resource.assert_called_once_with(resourceArn=ARN, tags=[{"key": "Env", "value": "prod"}])
    client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["Team"])


@pytest.mark.parametrize("func,args", [(ecs.tag_cluster, ({"a": "b"},)), (ecs.untag_cluster, (["a"],))])
def test_tag_wrappers_error(func, args):
    client = MagicMock()
    client.tag_resource.side_effect = _client_error("AccessDeniedException")
    client.untag_resource.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        func(client, ARN, *args)


# Task definitions

TD_ARN = "arn:aws:ecs:us-east-1:123456789012:task-definition/my-family:3"


def _missing_task_definition_error():
    return botocore.exceptions.ClientError(
        {"Error": {"Code": "ClientException", "Message": "Unable to describe task definition."}}, "operation"
    )


def test_get_task_definition_converts_tags():
    client = MagicMock()
    client.describe_task_definition.return_value = {
        "taskDefinition": {"family": "my-family", "revision": 3},
        "tags": [{"key": "Env", "value": "prod"}],
    }

    assert ecs.get_task_definition(client, "my-family") == {
        "family": "my-family",
        "revision": 3,
        "tags": {"Env": "prod"},
    }
    client.describe_task_definition.assert_called_once_with(taskDefinition="my-family", include=["TAGS"])


def test_get_task_definition_missing_returns_none():
    client = MagicMock()
    client.describe_task_definition.side_effect = _missing_task_definition_error()

    assert ecs.get_task_definition(client, "my-family:99") is None


@pytest.mark.parametrize(
    "error",
    [
        _client_error("AccessDeniedException"),
        botocore.exceptions.ClientError({"Error": {"Code": "ClientException", "Message": "Other"}}, "operation"),
    ],
)
def test_get_task_definition_other_errors_raise(error):
    client = MagicMock()
    client.describe_task_definition.side_effect = error

    with pytest.raises(ecs.AnsibleEcsError, match="describe task definition my-family"):
        ecs.get_task_definition(client, "my-family")


@pytest.mark.parametrize(
    "family,expected",
    [
        ("my-family", dict(status="INACTIVE", sort="DESC", familyPrefix="my-family")),
        (None, dict(status="INACTIVE", sort="DESC")),
    ],
)
def test_list_task_definition_arns(family, expected):
    client = MagicMock()
    client.get_paginator.return_value.paginate.return_value.build_full_result.return_value = {
        "taskDefinitionArns": [TD_ARN]
    }

    assert ecs.list_task_definition_arns(client, family, "INACTIVE", sort="DESC") == [TD_ARN]
    client.get_paginator.assert_called_once_with("list_task_definitions")
    client.get_paginator.return_value.paginate.assert_called_once_with(**expected)


def test_list_task_definition_arns_error():
    client = MagicMock()
    client.get_paginator.return_value.paginate.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError, match="list task definitions"):
        ecs.list_task_definition_arns(client)


def test_register_task_definition_converts_tags():
    client = MagicMock()
    client.register_task_definition.return_value = {
        "taskDefinition": {"family": "my-family", "revision": 1},
        "tags": [{"key": "Env", "value": "prod"}],
    }

    result = ecs.register_task_definition(client, family="my-family", containerDefinitions=[])

    assert result == {"family": "my-family", "revision": 1, "tags": {"Env": "prod"}}
    client.register_task_definition.assert_called_once_with(family="my-family", containerDefinitions=[])


def test_register_task_definition_without_tags():
    client = MagicMock()
    client.register_task_definition.return_value = {"taskDefinition": {"family": "my-family"}}

    assert ecs.register_task_definition(client, family="my-family")["tags"] == {}


def test_deregister_and_delete_task_definitions():
    client = MagicMock()
    client.deregister_task_definition.return_value = {"taskDefinition": {"status": "INACTIVE"}}
    client.delete_task_definitions.return_value = {"taskDefinitions": [], "failures": []}

    assert ecs.deregister_task_definition(client, TD_ARN) == {"status": "INACTIVE"}
    assert ecs.delete_task_definitions(client, [TD_ARN]) == {"taskDefinitions": [], "failures": []}
    client.deregister_task_definition.assert_called_once_with(taskDefinition=TD_ARN)
    client.delete_task_definitions.assert_called_once_with(taskDefinitions=[TD_ARN])


@pytest.mark.parametrize(
    "func,method,args",
    [
        (ecs.register_task_definition, "register_task_definition", ()),
        (ecs.deregister_task_definition, "deregister_task_definition", (TD_ARN,)),
        (ecs.delete_task_definitions, "delete_task_definitions", ([TD_ARN],)),
    ],
)
def test_task_definition_write_wrappers_error(func, method, args):
    client = MagicMock()
    getattr(client, method).side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        func(client, *args)


def test_tag_and_untag_ecs_resource():
    client = MagicMock()

    ecs.tag_ecs_resource(client, TD_ARN, {"Env": "prod"})
    ecs.untag_ecs_resource(client, TD_ARN, ["Team"])

    client.tag_resource.assert_called_once_with(resourceArn=TD_ARN, tags=[{"key": "Env", "value": "prod"}])
    client.untag_resource.assert_called_once_with(resourceArn=TD_ARN, tagKeys=["Team"])


def test_ensure_ecs_tags_none_leaves_tags_alone():
    client = MagicMock()

    assert ecs.ensure_ecs_tags(client, TD_ARN, {"a": "1"}, None, True, False) == (False, {"a": "1"})
    client.tag_resource.assert_not_called()
    client.untag_resource.assert_not_called()


def test_ensure_ecs_tags_no_change():
    client = MagicMock()

    assert ecs.ensure_ecs_tags(client, TD_ARN, {"a": "1"}, {"a": "1"}, True, False) == (False, {"a": "1"})
    client.tag_resource.assert_not_called()


def test_ensure_ecs_tags_adds_and_removes():
    client = MagicMock()

    changed, tags = ecs.ensure_ecs_tags(client, TD_ARN, {"a": "1", "b": "2"}, {"a": "9"}, True, False)

    assert changed is True
    assert tags == {"a": "9"}
    client.untag_resource.assert_called_once_with(resourceArn=TD_ARN, tagKeys=["b"])
    client.tag_resource.assert_called_once_with(resourceArn=TD_ARN, tags=[{"key": "a", "value": "9"}])


def test_ensure_ecs_tags_without_purge_keeps_others():
    client = MagicMock()

    changed, tags = ecs.ensure_ecs_tags(client, TD_ARN, {"b": "2"}, {"a": "1"}, False, False)

    assert (changed, tags) == (True, {"a": "1", "b": "2"})
    client.untag_resource.assert_not_called()


def test_ensure_ecs_tags_check_mode_makes_no_calls():
    client = MagicMock()

    changed, tags = ecs.ensure_ecs_tags(client, TD_ARN, {"b": "2"}, {"a": "1"}, True, True)

    assert (changed, tags) == (True, {"a": "1"})
    client.tag_resource.assert_not_called()
    client.untag_resource.assert_not_called()


def _stubbed_waiter(responses):
    client = boto3.client("ecs", region_name="us-east-1", aws_access_key_id="a", aws_secret_access_key="b")
    stubber = Stubber(client)
    for response in responses:
        if isinstance(response, str):
            stubber.add_client_error("describe_task_definition", service_error_code=response, service_message="msg")
        else:
            stubber.add_response("describe_task_definition", {"taskDefinition": response})
    stubber.activate()
    return ecs.get_ecs_waiter(client, "task_definition_deleted"), stubber


def test_task_definition_deleted_waiter_succeeds_once_gone():
    waiter, stubber = _stubbed_waiter([{"status": "DELETE_IN_PROGRESS"}, "ClientException"])

    waiter.wait(taskDefinition=TD_ARN, WaiterConfig={"Delay": 0, "MaxAttempts": 3})

    stubber.assert_no_pending_responses()


def test_task_definition_deleted_waiter_stops_on_other_errors():
    waiter, dummy = _stubbed_waiter(["AccessDeniedException"])

    with pytest.raises(botocore.exceptions.WaiterError):
        waiter.wait(taskDefinition=TD_ARN, WaiterConfig={"Delay": 0, "MaxAttempts": 3})


def test_task_definition_deleted_waiter_times_out():
    waiter, dummy = _stubbed_waiter([{"status": "DELETE_IN_PROGRESS"}, {"status": "DELETE_IN_PROGRESS"}])

    with pytest.raises(botocore.exceptions.WaiterError, match="Max attempts exceeded"):
        waiter.wait(taskDefinition=TD_ARN, WaiterConfig={"Delay": 0, "MaxAttempts": 2})
