# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    import botocore
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils import eks

CLUSTER = "test-cluster"
NAME = "test-profile"
ARN = f"arn:aws:eks:us-east-1:123456789012:fargateprofile/{CLUSTER}/{NAME}/abcd"


def client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": "error"}}, "operation")


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestDescribeCluster:
    def test_found(self, client):
        client.describe_cluster.return_value = {"cluster": {"name": CLUSTER}}

        assert eks.describe_cluster(client, CLUSTER) == {"name": CLUSTER}
        client.describe_cluster.assert_called_once_with(name=CLUSTER)

    def test_missing_returns_none(self, client):
        client.describe_cluster.side_effect = client_error("ResourceNotFoundException")

        assert eks.describe_cluster(client, CLUSTER) is None

    def test_other_error_raises(self, client):
        client.describe_cluster.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to describe EKS cluster {CLUSTER}"):
            eks.describe_cluster(client, CLUSTER)


class TestListClusters:
    def test_found(self, client):
        paginate = client.get_paginator.return_value.paginate
        paginate.return_value.build_full_result.return_value = {"clusters": ["a", "b"]}

        assert eks.list_clusters(client) == ["a", "b"]
        client.get_paginator.assert_called_once_with("list_clusters")

    def test_error_raises(self, client):
        paginate = client.get_paginator.return_value.paginate
        paginate.return_value.build_full_result.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to list EKS clusters"):
            eks.list_clusters(client)


class TestClusterWrites:
    def test_create(self, client):
        client.create_cluster.return_value = {"cluster": {"status": "CREATING"}}

        assert eks.create_cluster(client, CLUSTER, roleArn="role") == {"status": "CREATING"}
        client.create_cluster.assert_called_once_with(name=CLUSTER, roleArn="role")

    def test_create_error_raises(self, client):
        client.create_cluster.side_effect = client_error("InvalidParameterException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to create EKS cluster {CLUSTER}"):
            eks.create_cluster(client, CLUSTER)

    def test_delete(self, client):
        assert eks.delete_cluster(client, CLUSTER) is True
        client.delete_cluster.assert_called_once_with(name=CLUSTER)

    def test_delete_missing_returns_false(self, client):
        client.delete_cluster.side_effect = client_error("ResourceNotFoundException")

        assert eks.delete_cluster(client, CLUSTER) is False

    def test_delete_error_raises(self, client):
        client.delete_cluster.side_effect = client_error("ResourceInUseException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to delete EKS cluster {CLUSTER}"):
            eks.delete_cluster(client, CLUSTER)

    def test_update_version(self, client):
        client.update_cluster_version.return_value = {"update": {"id": "1234"}}

        assert eks.update_cluster_version(client, CLUSTER, "1.33", clientRequestToken="t") == {"id": "1234"}
        client.update_cluster_version.assert_called_once_with(name=CLUSTER, version="1.33", clientRequestToken="t")

    def test_update_version_error_raises(self, client):
        client.update_cluster_version.side_effect = client_error("InvalidParameterException")

        with pytest.raises(
            eks.AnsibleEKSError, match=f"Failed to update the Kubernetes version of EKS cluster {CLUSTER}"
        ):
            eks.update_cluster_version(client, CLUSTER, "1.40")


class TestClusterUpdateWaiter:
    def test_success(self):
        client = botocore.session.get_session().create_client("eks", region_name="us-east-1")
        with patch.object(client, "describe_update", create=True) as describe_update:
            describe_update.side_effect = [{"update": {"status": "InProgress"}}, {"update": {"status": "Successful"}}]
            waiter = eks.get_eks_waiter(client, "cluster_update_complete")
            waiter.wait(name=CLUSTER, updateId="1234", WaiterConfig=dict(Delay=0, MaxAttempts=3))

        assert describe_update.call_count == 2
        describe_update.assert_called_with(name=CLUSTER, updateId="1234")

    @pytest.mark.parametrize("status", ["Failed", "Cancelled"])
    def test_failure(self, status):
        client = botocore.session.get_session().create_client("eks", region_name="us-east-1")
        with patch.object(client, "describe_update", create=True) as describe_update:
            describe_update.return_value = {"update": {"status": status}}
            waiter = eks.get_eks_waiter(client, "cluster_update_complete")
            with pytest.raises(botocore.exceptions.WaiterError, match="terminal failure state"):
                waiter.wait(name=CLUSTER, updateId="1234", WaiterConfig=dict(Delay=0, MaxAttempts=3))

        describe_update.assert_called_once()


class TestDescribeFargateProfile:
    def test_found(self, client):
        client.describe_fargate_profile.return_value = {"fargateProfile": {"fargateProfileName": NAME}}

        assert eks.describe_fargate_profile(client, CLUSTER, NAME) == {"fargateProfileName": NAME}
        client.describe_fargate_profile.assert_called_once_with(clusterName=CLUSTER, fargateProfileName=NAME)

    def test_missing_returns_none(self, client):
        client.describe_fargate_profile.side_effect = client_error("ResourceNotFoundException")

        assert eks.describe_fargate_profile(client, CLUSTER, NAME) is None

    def test_other_error_raises(self, client):
        client.describe_fargate_profile.side_effect = client_error("AccessDeniedException")

        with pytest.raises(
            eks.AnsibleEKSError, match=f"Failed to describe Fargate profile {NAME} of cluster {CLUSTER}"
        ):
            eks.describe_fargate_profile(client, CLUSTER, NAME)


class TestListFargateProfiles:
    def test_found(self, client):
        paginate = client.get_paginator.return_value.paginate
        paginate.return_value.build_full_result.return_value = {"fargateProfileNames": ["a", "b"]}

        assert eks.list_fargate_profiles(client, CLUSTER) == ["a", "b"]
        client.get_paginator.assert_called_once_with("list_fargate_profiles")
        paginate.assert_called_once_with(clusterName=CLUSTER)

    def test_missing_cluster_returns_empty_list(self, client):
        paginate = client.get_paginator.return_value.paginate
        paginate.return_value.build_full_result.side_effect = client_error("ResourceNotFoundException")

        assert eks.list_fargate_profiles(client, CLUSTER) == []

    def test_other_error_raises(self, client):
        paginate = client.get_paginator.return_value.paginate
        paginate.return_value.build_full_result.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to list Fargate profiles of cluster {CLUSTER}"):
            eks.list_fargate_profiles(client, CLUSTER)


class TestWrites:
    def test_create(self, client):
        client.create_fargate_profile.return_value = {"fargateProfile": {"status": "CREATING"}}

        assert eks.create_fargate_profile(client, CLUSTER, NAME, subnets=["subnet-1"]) == {"status": "CREATING"}
        client.create_fargate_profile.assert_called_once_with(
            clusterName=CLUSTER, fargateProfileName=NAME, subnets=["subnet-1"]
        )

    def test_create_error_raises(self, client):
        client.create_fargate_profile.side_effect = client_error("InvalidParameterException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to create Fargate profile {NAME} in cluster {CLUSTER}"):
            eks.create_fargate_profile(client, CLUSTER, NAME)

    def test_delete(self, client):
        assert eks.delete_fargate_profile(client, CLUSTER, NAME) is True
        client.delete_fargate_profile.assert_called_once_with(clusterName=CLUSTER, fargateProfileName=NAME)

    def test_delete_missing_returns_false(self, client):
        client.delete_fargate_profile.side_effect = client_error("ResourceNotFoundException")

        assert eks.delete_fargate_profile(client, CLUSTER, NAME) is False

    def test_delete_error_raises(self, client):
        client.delete_fargate_profile.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to delete Fargate profile {NAME} of cluster {CLUSTER}"):
            eks.delete_fargate_profile(client, CLUSTER, NAME)

    def test_create_tags(self, client):
        eks.create_eks_tags(client, ARN, {"env": "test"})

        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"env": "test"})

    def test_delete_tags(self, client):
        eks.delete_eks_tags(client, ARN, ["env"])

        client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["env"])

    @pytest.mark.parametrize(
        ("wrapper", "method", "argument", "message"),
        [
            pytest.param(eks.create_eks_tags, "tag_resource", {"env": "test"}, "add tags to", id="tag"),
            pytest.param(eks.delete_eks_tags, "untag_resource", ["env"], "remove tags from", id="untag"),
        ],
    )
    def test_tags_error_raises(self, client, wrapper, method, argument, message):
        getattr(client, method).side_effect = client_error("BadRequestException")

        with pytest.raises(eks.AnsibleEKSError, match=f"Failed to {message} {ARN}"):
            wrapper(client, ARN, argument)


class TestEnsureEksTags:
    def test_tags_none_makes_no_call(self, client):
        assert eks.ensure_eks_tags(client, ARN, {"env": "test"}, None) is False
        client.tag_resource.assert_not_called()
        client.untag_resource.assert_not_called()

    def test_same_tags_unchanged(self, client):
        assert eks.ensure_eks_tags(client, ARN, {"env": "test"}, {"env": "test"}) is False
        client.tag_resource.assert_not_called()
        client.untag_resource.assert_not_called()

    def test_add_and_purge(self, client):
        assert eks.ensure_eks_tags(client, ARN, {"env": "test", "old": "x"}, {"env": "prod", "new": "y"}) is True
        client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["old"])
        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"env": "prod", "new": "y"})

    def test_no_purge_keeps_existing(self, client):
        assert eks.ensure_eks_tags(client, ARN, {"old": "x"}, {"new": "y"}, purge_tags=False) is True
        client.untag_resource.assert_not_called()
        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"new": "y"})

    def test_no_current_tags(self, client):
        assert eks.ensure_eks_tags(client, ARN, None, {"CostCenter": "1"}) is True
        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"CostCenter": "1"})

    def test_check_mode_makes_no_call(self, client):
        assert eks.ensure_eks_tags(client, ARN, {"old": "x"}, {"new": "y"}, check_mode=True) is True
        client.tag_resource.assert_not_called()
        client.untag_resource.assert_not_called()
