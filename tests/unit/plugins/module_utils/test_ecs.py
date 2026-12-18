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


# Container instances and their attributes

INSTANCE_ARN = "arn:aws:ecs:eu-west-1:123456789012:container-instance/my-cluster/0123456789abcdef"


def _paginator_client(arns):
    client = MagicMock()
    paginator = client.get_paginator.return_value
    paginator.paginate.return_value.build_full_result.return_value = {"containerInstanceArns": arns}
    return client


def test_list_container_instance_arns():
    client = _paginator_client([INSTANCE_ARN])

    assert ecs.list_container_instance_arns(client, NAME) == [INSTANCE_ARN]
    client.get_paginator.assert_called_once_with("list_container_instances")
    client.get_paginator.return_value.paginate.assert_called_once_with(cluster=NAME)


@pytest.mark.parametrize("code", ["ClusterNotFoundException", "TargetNotFoundException"])
def test_list_container_instance_arns_missing(code):
    client = MagicMock()
    client.get_paginator.return_value.paginate.return_value.build_full_result.side_effect = _client_error(code)

    assert ecs.list_container_instance_arns(client, NAME) == []


def test_list_container_instance_arns_error():
    client = MagicMock()
    client.get_paginator.return_value.paginate.return_value.build_full_result.side_effect = _client_error(
        "AccessDeniedException"
    )

    with pytest.raises(ecs.AnsibleEcsError, match="list container instances of cluster my-cluster"):
        ecs.list_container_instance_arns(client, NAME)


def test_describe_container_instances():
    client = MagicMock()
    client.describe_container_instances.return_value = {"containerInstances": [{"ec2InstanceId": "i-1"}]}

    assert ecs.describe_container_instances(client, NAME, [INSTANCE_ARN]) == [{"ec2InstanceId": "i-1"}]
    client.describe_container_instances.assert_called_once_with(cluster=NAME, containerInstances=[INSTANCE_ARN])


def test_describe_container_instances_missing_cluster():
    client = MagicMock()
    client.describe_container_instances.side_effect = _client_error("ClusterNotFoundException")

    assert ecs.describe_container_instances(client, NAME, [INSTANCE_ARN]) == []


def test_describe_container_instances_error():
    client = MagicMock()
    client.describe_container_instances.side_effect = _client_error("InvalidParameterException")

    with pytest.raises(ecs.AnsibleEcsError, match="describe container instances of cluster my-cluster"):
        ecs.describe_container_instances(client, NAME, [INSTANCE_ARN])


def test_find_container_instance_found():
    client = _paginator_client([INSTANCE_ARN])
    client.describe_container_instances.return_value = {
        "containerInstances": [{"ec2InstanceId": "i-other"}, {"ec2InstanceId": "i-1", "status": "ACTIVE"}]
    }

    assert ecs.find_container_instance(client, NAME, "i-1") == {"ec2InstanceId": "i-1", "status": "ACTIVE"}


def test_find_container_instance_not_found():
    client = _paginator_client([INSTANCE_ARN])
    client.describe_container_instances.return_value = {"containerInstances": [{"ec2InstanceId": "i-other"}]}

    assert ecs.find_container_instance(client, NAME, "i-1") is None


def test_find_container_instance_empty_cluster_makes_no_describe_call():
    client = _paginator_client([])

    assert ecs.find_container_instance(client, NAME, "i-1") is None
    client.describe_container_instances.assert_not_called()


def test_find_container_instance_missing_cluster():
    client = MagicMock()
    client.get_paginator.return_value.paginate.return_value.build_full_result.side_effect = _client_error(
        "ClusterNotFoundException"
    )

    assert ecs.find_container_instance(client, NAME, "i-1") is None


def test_find_container_instance_describes_in_batches_of_100():
    arns = [f"{INSTANCE_ARN}{i}" for i in range(250)]
    client = _paginator_client(arns)
    client.describe_container_instances.side_effect = [
        {"containerInstances": [{"ec2InstanceId": "i-a"}]},
        {"containerInstances": [{"ec2InstanceId": "i-b"}]},
        {"containerInstances": [{"ec2InstanceId": "i-wanted"}]},
    ]

    assert ecs.find_container_instance(client, NAME, "i-wanted") == {"ec2InstanceId": "i-wanted"}
    batches = [call.kwargs["containerInstances"] for call in client.describe_container_instances.call_args_list]
    assert [len(batch) for batch in batches] == [100, 100, 50]


def test_find_container_instance_stops_at_the_matching_batch():
    arns = [f"{INSTANCE_ARN}{i}" for i in range(250)]
    client = _paginator_client(arns)
    client.describe_container_instances.return_value = {"containerInstances": [{"ec2InstanceId": "i-1"}]}

    assert ecs.find_container_instance(client, NAME, "i-1") == {"ec2InstanceId": "i-1"}
    assert client.describe_container_instances.call_count == 1


def test_update_attributes():
    client = MagicMock()
    attributes = [{"targetType": "container-instance", "targetId": INSTANCE_ARN, "name": "flavor", "value": "test"}]
    client.put_attributes.return_value = {"attributes": attributes}

    assert ecs.update_attributes(client, NAME, attributes) == attributes
    client.put_attributes.assert_called_once_with(cluster=NAME, attributes=attributes)


@pytest.mark.parametrize("code", ["TargetNotFoundException", "AttributeLimitExceededException"])
def test_update_attributes_error(code):
    client = MagicMock()
    client.put_attributes.side_effect = _client_error(code)

    with pytest.raises(ecs.AnsibleEcsError, match="update attributes of container instances in cluster my-cluster"):
        ecs.update_attributes(client, NAME, [])


def test_delete_attributes():
    client = MagicMock()
    attributes = [{"targetType": "container-instance", "targetId": INSTANCE_ARN, "name": "flavor"}]

    assert ecs.delete_attributes(client, NAME, attributes) is True
    client.delete_attributes.assert_called_once_with(cluster=NAME, attributes=attributes)


@pytest.mark.parametrize("code", ["ClusterNotFoundException", "TargetNotFoundException"])
def test_delete_attributes_missing(code):
    client = MagicMock()
    client.delete_attributes.side_effect = _client_error(code)

    assert ecs.delete_attributes(client, NAME, []) is False


def test_delete_attributes_error():
    client = MagicMock()
    client.delete_attributes.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError, match="delete attributes of container instances in cluster my-cluster"):
        ecs.delete_attributes(client, NAME, [])
