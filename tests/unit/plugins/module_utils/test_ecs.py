# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock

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
