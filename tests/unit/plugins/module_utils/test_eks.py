# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock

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


class TestNodegroupWrappers:
    def test_describe_found(self, client):
        client.describe_nodegroup.return_value = {"nodegroup": {"nodegroupName": "workers"}}

        assert eks.describe_nodegroup(client, CLUSTER, "workers") == {"nodegroupName": "workers"}
        client.describe_nodegroup.assert_called_once_with(clusterName=CLUSTER, nodegroupName="workers")

    def test_describe_missing_returns_none(self, client):
        client.describe_nodegroup.side_effect = client_error("ResourceNotFoundException")

        assert eks.describe_nodegroup(client, CLUSTER, "workers") is None

    def test_describe_other_error_raises(self, client):
        client.describe_nodegroup.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to describe node group workers"):
            eks.describe_nodegroup(client, CLUSTER, "workers")

    def test_create_nodegroup(self, client):
        client.create_nodegroup.return_value = {"nodegroup": {"status": "CREATING"}}

        assert eks.create_nodegroup(client, CLUSTER, "workers", tags={"CostCenter": "1"}) == {"status": "CREATING"}
        client.create_nodegroup.assert_called_once_with(
            clusterName=CLUSTER, nodegroupName="workers", tags={"CostCenter": "1"}
        )

    def test_create_nodegroup_error_raises(self, client):
        client.create_nodegroup.side_effect = client_error("InvalidParameterException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to create node group workers"):
            eks.create_nodegroup(client, CLUSTER, "workers")

    def test_update_nodegroup_config(self, client):
        client.update_nodegroup_config.return_value = {"update": {"id": "update-1"}}

        assert eks.update_nodegroup_config(client, CLUSTER, "workers", scalingConfig={"desiredSize": 2}) == {
            "id": "update-1"
        }
        client.update_nodegroup_config.assert_called_once_with(
            clusterName=CLUSTER, nodegroupName="workers", scalingConfig={"desiredSize": 2}
        )

    def test_update_nodegroup_config_error_raises(self, client):
        client.update_nodegroup_config.side_effect = client_error("ResourceInUseException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to update node group workers configuration"):
            eks.update_nodegroup_config(client, CLUSTER, "workers", scalingConfig={"desiredSize": 2})

    def test_update_nodegroup_version(self, client):
        client.update_nodegroup_version.return_value = {"update": {"id": "update-2"}}

        assert eks.update_nodegroup_version(client, CLUSTER, "workers", launchTemplate={"version": "2"}) == {
            "id": "update-2"
        }
        client.update_nodegroup_version.assert_called_once_with(
            clusterName=CLUSTER, nodegroupName="workers", launchTemplate={"version": "2"}
        )

    def test_update_nodegroup_version_error_raises(self, client):
        client.update_nodegroup_version.side_effect = client_error("ResourceInUseException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to update node group workers version"):
            eks.update_nodegroup_version(client, CLUSTER, "workers", launchTemplate={"version": "2"})

    def test_describe_update(self, client):
        client.describe_update.return_value = {"update": {"status": "Successful"}}

        assert eks.describe_nodegroup_update(client, CLUSTER, "workers", "update-1") == {"status": "Successful"}
        client.describe_update.assert_called_once_with(name=CLUSTER, nodegroupName="workers", updateId="update-1")

    def test_describe_update_error_raises(self, client):
        client.describe_update.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to describe update update-1"):
            eks.describe_nodegroup_update(client, CLUSTER, "workers", "update-1")

    def test_delete_nodegroup(self, client):
        assert eks.delete_nodegroup(client, CLUSTER, "workers") is True
        client.delete_nodegroup.assert_called_once_with(clusterName=CLUSTER, nodegroupName="workers")

    def test_delete_missing_returns_false(self, client):
        client.delete_nodegroup.side_effect = client_error("ResourceNotFoundException")

        assert eks.delete_nodegroup(client, CLUSTER, "workers") is False

    def test_delete_other_error_raises(self, client):
        client.delete_nodegroup.side_effect = client_error("AccessDeniedException")

        with pytest.raises(eks.AnsibleEKSError, match="Failed to delete node group workers"):
            eks.delete_nodegroup(client, CLUSTER, "workers")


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
