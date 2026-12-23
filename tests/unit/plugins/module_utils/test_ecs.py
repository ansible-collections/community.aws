# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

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


TASK_ARN = "arn:aws:ecs:eu-west-1:123456789012:task/my-cluster/0123456789abcdef"


def test_run_task_returns_the_whole_response():
    client = MagicMock()
    client.run_task.return_value = {"tasks": [], "failures": [{"reason": "RESOURCE:MEMORY"}]}

    assert ecs.run_task(client, cluster=NAME, taskDefinition="app") == client.run_task.return_value
    client.run_task.assert_called_once_with(cluster=NAME, taskDefinition="app")


def test_start_task_returns_the_whole_response():
    client = MagicMock()
    client.start_task.return_value = {"tasks": [{"taskArn": TASK_ARN}], "failures": []}

    assert ecs.start_task(client, cluster=NAME) == client.start_task.return_value


def test_stop_task():
    client = MagicMock()
    client.stop_task.return_value = {"task": {"taskArn": TASK_ARN}}

    assert ecs.stop_task(client, NAME, TASK_ARN) == {"taskArn": TASK_ARN}
    client.stop_task.assert_called_once_with(cluster=NAME, task=TASK_ARN)


def test_describe_tasks_includes_tags():
    client = MagicMock()
    client.describe_tasks.return_value = {"tasks": [], "failures": []}

    assert ecs.describe_tasks(client, NAME, [TASK_ARN]) == {"tasks": [], "failures": []}
    client.describe_tasks.assert_called_once_with(cluster=NAME, tasks=[TASK_ARN], include=["TAGS"])


@pytest.mark.parametrize(
    "func,method,args,kwargs",
    [
        (ecs.run_task, "run_task", [], {"cluster": NAME}),
        (ecs.start_task, "start_task", [], {"cluster": NAME}),
        (ecs.stop_task, "stop_task", [NAME, TASK_ARN], {}),
        (ecs.describe_tasks, "describe_tasks", [NAME, [TASK_ARN]], {}),
    ],
)
def test_task_wrappers_error(func, method, args, kwargs):
    client = MagicMock()
    getattr(client, method).side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        func(client, *args, **kwargs)


@pytest.mark.parametrize("value,expected", [(True, "ENABLED"), (False, "DISABLED")])
def test_format_network_configuration_public_ip(value, expected):
    result = ecs.format_network_configuration(MagicMock(), {"subnets": ["subnet-1"], "assign_public_ip": value})

    assert result == {"awsvpcConfiguration": {"subnets": ["subnet-1"], "assignPublicIp": expected}}


def test_format_network_configuration_ids_need_no_lookup():
    client = MagicMock()
    config = {"subnets": ["subnet-1"], "security_groups": ["sg-1"], "assign_public_ip": None}

    result = ecs.format_network_configuration(client, config)

    assert result == {"awsvpcConfiguration": {"subnets": ["subnet-1"], "securityGroups": ["sg-1"]}}
    assert client.method_calls == []


@pytest.mark.parametrize("config", [{}, {"subnets": None}])
def test_format_network_configuration_without_subnets(config):
    client = MagicMock()

    with pytest.raises(ecs.AnsibleEcsError, match="must include subnets"):
        ecs.format_network_configuration(client, config)


@patch.object(ecs, "get_ec2_security_group_ids_from_names", return_value=["sg-1"])
@patch.object(ecs, "describe_subnets", return_value=[{"VpcId": "vpc-1"}])
def test_format_network_configuration_group_names(describe, lookup):
    client = MagicMock()

    result = ecs.format_network_configuration(client, {"subnets": ["subnet-1"], "security_groups": ["web"]})

    assert result["awsvpcConfiguration"]["securityGroups"] == ["sg-1"]
    describe.assert_called_once_with(client, SubnetIds=["subnet-1"])
    lookup.assert_called_once_with(["web"], client, "vpc-1")


@patch.object(ecs, "describe_subnets", return_value=[])
def test_format_network_configuration_missing_subnet(describe):
    client = MagicMock()
    config = {"subnets": ["subnet-1"], "security_groups": ["web"]}

    with pytest.raises(ecs.AnsibleEcsError, match="does not exist"):
        ecs.format_network_configuration(client, config)


@pytest.mark.parametrize("error", [ValueError("not valid"), _client_error("AccessDeniedException")])
@patch.object(ecs, "describe_subnets", return_value=[{"VpcId": "vpc-1"}])
def test_format_network_configuration_lookup_error(describe, error):
    client = MagicMock()
    config = {"subnets": ["subnet-1"], "security_groups": ["web"]}

    with patch.object(ecs, "get_ec2_security_group_ids_from_names", side_effect=error):
        with pytest.raises(ecs.AnsibleEcsError, match="Couldn't look up security groups"):
            ecs.format_network_configuration(client, config)
