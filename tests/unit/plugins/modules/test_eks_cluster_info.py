# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    import botocore
except ImportError:
    pass

from ansible_collections.community.aws.plugins.module_utils.eks import AnsibleEKSError
from ansible_collections.community.aws.plugins.modules import eks_cluster_info

MOD = "ansible_collections.community.aws.plugins.modules.eks_cluster_info"


class AnsibleFailJson(Exception):
    """Raised by the mocked module.fail_json to halt execution like the real one does"""


def make_cluster(name):
    return dict(name=name, roleArn="arn:aws:iam::123456789012:role/eks", tags={"CostCenter": "1"})


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.params = dict(cluster_name=None)
    module.fail_json_aws.side_effect = AnsibleFailJson
    module.fail_json_aws_error.side_effect = AnsibleFailJson
    with patch(f"{MOD}.AnsibleAWSModule", return_value=module):
        yield module


class TestMain:
    def test_by_name(self, module):
        module.params["cluster_name"] = "a"

        with patch(f"{MOD}.describe_cluster", return_value=make_cluster("a")) as describe, patch(
            f"{MOD}.list_clusters"
        ) as list_clusters:
            eks_cluster_info.main()

        describe.assert_called_once_with(module.client.return_value, "a")
        list_clusters.assert_not_called()
        module.exit_json.assert_called_once_with(
            changed=False,
            msg="Found 1 EKS cluster(s).",
            clusters=[dict(name="a", role_arn="arn:aws:iam::123456789012:role/eks", tags={"CostCenter": "1"})],
        )

    def test_missing_name_is_empty(self, module):
        module.params["cluster_name"] = "a"

        with patch(f"{MOD}.describe_cluster", return_value=None):
            eks_cluster_info.main()

        module.exit_json.assert_called_once_with(changed=False, msg="Found 0 EKS cluster(s).", clusters=[])

    def test_all_skips_vanished(self, module):
        clusters = {"a": make_cluster("a"), "gone": None, "b": make_cluster("b")}

        with patch(f"{MOD}.list_clusters", return_value=list(clusters)), patch(
            f"{MOD}.describe_cluster", side_effect=lambda _client, name: clusters[name]
        ):
            eks_cluster_info.main()

        result = module.exit_json.call_args.kwargs
        assert [cluster["name"] for cluster in result["clusters"]] == ["a", "b"]
        assert result["changed"] is False

    def test_aws_error(self, module):
        error = AnsibleEKSError(message="Failed to list EKS clusters")

        with patch(f"{MOD}.list_clusters", side_effect=error):
            with pytest.raises(AnsibleFailJson):
                eks_cluster_info.main()

        module.fail_json_aws_error.assert_called_once_with(error)

    def test_client_error(self, module):
        module.client.side_effect = botocore.exceptions.NoCredentialsError()

        with pytest.raises(AnsibleFailJson):
            eks_cluster_info.main()

        assert module.fail_json_aws.call_args.kwargs["msg"] == "Failed to connect to AWS."
