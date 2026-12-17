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
from ansible_collections.community.aws.plugins.modules import eks_cluster

MOD = "ansible_collections.community.aws.plugins.modules.eks_cluster"

NAME = "test-cluster"
ROLE = "arn:aws:iam::123456789012:role/eks"
ARN = f"arn:aws:eks:us-east-1:123456789012:cluster/{NAME}"


class AnsibleFailJson(Exception):
    """Raised by the mocked module.fail_json to halt execution like the real one does"""


def default_params(**overrides):
    params = dict(
        cluster_name=NAME,
        version=None,
        role_arn=ROLE,
        subnets=["subnet-1", "subnet-2"],
        security_groups=None,
        tags=None,
        purge_tags=True,
        state="present",
        wait=False,
        wait_timeout=1200,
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


def make_cluster(**overrides):
    cluster = dict(
        name=NAME,
        arn=ARN,
        version="1.32",
        roleArn=ROLE,
        status="ACTIVE",
        resourcesVpcConfig=dict(subnetIds=["subnet-2", "subnet-1"], securityGroupIds=["sg-2", "sg-1"], vpcId="vpc-1"),
        tags={"CostCenter": "1"},
        health=dict(issues=[]),
    )
    cluster.update(overrides)
    return cluster


def waiter_error(last_response=None, reason="Waiter encountered a terminal failure state"):
    return botocore.exceptions.WaiterError(name="ClusterActive", reason=reason, last_response=last_response or {})


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestFormatCluster:
    def test_none_is_empty(self):
        assert eks_cluster._format_cluster(None) == {}

    def test_keeps_tag_keys(self):
        result = eks_cluster._format_cluster(make_cluster(identity=dict(oidc=dict(issuer="https://oidc"))))

        assert result["role_arn"] == ROLE
        assert result["resources_vpc_config"]["subnet_ids"] == ["subnet-2", "subnet-1"]
        assert result["identity"] == dict(oidc=dict(issuer="https://oidc"))
        assert result["tags"] == {"CostCenter": "1"}

    def test_missing_tags_are_empty(self):
        cluster = make_cluster()
        del cluster["tags"]

        assert eks_cluster._format_cluster(cluster)["tags"] == {}


class TestWaitForClusterStatus:
    def test_no_wait_does_not_call_waiter(self, client):
        eks_cluster._wait_for_cluster_status(client, make_module(wait=False), "cluster_active")

        client.get_waiter.assert_not_called()

    @pytest.mark.parametrize(
        ("wait", "force"), [pytest.param(True, False, id="wait"), pytest.param(False, True, id="force")]
    )
    def test_waits(self, client, wait, force):
        module = make_module(wait=wait, wait_timeout=120)

        eks_cluster._wait_for_cluster_status(client, module, "cluster_deleted", force=force)

        client.get_waiter.assert_called_once_with("cluster_deleted")
        client.get_waiter.return_value.wait.assert_called_once_with(
            name=NAME, WaiterConfig=dict(Delay=30, MaxAttempts=5)
        )

    def test_failed_status_reports_reason(self, client):
        module = make_module(wait=True)
        cluster = dict(status="FAILED", health=dict(issues=[dict(code="IamRoleNotFound", message="Role missing")]))
        client.get_waiter.return_value.wait.side_effect = waiter_error(dict(cluster=cluster))

        with pytest.raises(AnsibleFailJson):
            eks_cluster._wait_for_cluster_status(client, module, "cluster_active")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert msg.startswith(f"Failed waiting for EKS cluster {NAME} to be active")
        assert "Status: FAILED." in msg
        assert "Health issues: IamRoleNotFound: Role missing." in msg

    def test_timeout_fails(self, client):
        module = make_module(wait=True)
        client.get_waiter.return_value.wait.side_effect = waiter_error(reason="Max attempts exceeded")

        with pytest.raises(AnsibleFailJson):
            eks_cluster._wait_for_cluster_status(client, module, "cluster_deleted")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert msg.startswith(f"Failed waiting for EKS cluster {NAME} to be deleted")
        assert "Max attempts exceeded" in msg
        assert "Status:" not in msg


class TestWaitForClusterUpdate:
    def test_no_wait_does_not_call_waiter(self, client):
        with patch(f"{MOD}.get_eks_waiter") as get_waiter:
            eks_cluster._wait_for_cluster_update(client, make_module(wait=False), "1234")

        get_waiter.assert_not_called()

    def test_waits(self, client):
        with patch(f"{MOD}.get_eks_waiter") as get_waiter:
            eks_cluster._wait_for_cluster_update(client, make_module(wait=True, wait_timeout=120), "1234")

        get_waiter.assert_called_once_with(client, "cluster_update_complete")
        get_waiter.return_value.wait.assert_called_once_with(
            name=NAME, updateId="1234", WaiterConfig=dict(Delay=30, MaxAttempts=5)
        )

    def test_failed_update_reports_errors(self, client):
        module = make_module(wait=True)
        update = dict(status="Failed", errors=[dict(errorCode="InsufficientFreeAddresses", errorMessage="No IPs")])

        with patch(f"{MOD}.get_eks_waiter") as get_waiter:
            get_waiter.return_value.wait.side_effect = waiter_error(dict(update=update))
            with pytest.raises(AnsibleFailJson):
                eks_cluster._wait_for_cluster_update(client, module, "1234")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert msg.startswith(f"Failed waiting for update 1234 of EKS cluster {NAME} to finish")
        assert "Status: Failed." in msg
        assert "Errors: InsufficientFreeAddresses: No IPs." in msg

    def test_timeout_fails(self, client):
        module = make_module(wait=True)

        with patch(f"{MOD}.get_eks_waiter") as get_waiter:
            get_waiter.return_value.wait.side_effect = waiter_error(reason="Max attempts exceeded")
            with pytest.raises(AnsibleFailJson):
                eks_cluster._wait_for_cluster_update(client, module, "1234")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert "Max attempts exceeded" in msg
        assert "Errors:" not in msg


class TestStatusCheck:
    def test_missing(self, client):
        assert eks_cluster._cluster_status_check(client, make_module(), None) is None

    @pytest.mark.parametrize("status", ["CREATING", "ACTIVE", "UPDATING", "DELETING", "FAILED", "PENDING"])
    def test_absent_is_passed_through(self, client, status):
        cluster = make_cluster(status=status)

        assert eks_cluster._cluster_status_check(client, make_module(state="absent"), cluster) is cluster

    def test_active(self, client):
        cluster = make_cluster()

        assert eks_cluster._cluster_status_check(client, make_module(wait=True), cluster) is cluster

    def test_deleting_fails(self, client):
        module = make_module()

        with pytest.raises(AnsibleFailJson):
            eks_cluster._cluster_status_check(client, module, make_cluster(status="DELETING"))

        assert "is being deleted" in module.fail_json.call_args.kwargs["msg"]

    def test_failed_fails(self, client):
        module = make_module()
        cluster = make_cluster(status="FAILED", health=dict(issues=[dict(code="VpcNotFound", message="gone")]))

        with pytest.raises(AnsibleFailJson):
            eks_cluster._cluster_status_check(client, module, cluster)

        assert module.fail_json.call_args.kwargs["msg"] == (
            f"EKS cluster {NAME} is in status FAILED (VpcNotFound: gone). Delete it and create it again."
        )

    @pytest.mark.parametrize("status", ["CREATING", "UPDATING", "PENDING"])
    def test_transitional_without_wait(self, client, status):
        cluster = make_cluster(status=status)

        with patch(f"{MOD}._wait_for_cluster_status") as wait:
            assert eks_cluster._cluster_status_check(client, make_module(), cluster) is cluster

        wait.assert_not_called()

    @pytest.mark.parametrize("status", ["CREATING", "UPDATING", "PENDING"])
    def test_transitional_with_wait(self, client, status):
        module = make_module(wait=True)
        active = make_cluster()

        with patch(f"{MOD}._wait_for_cluster_status") as wait, patch(f"{MOD}.describe_cluster", return_value=active):
            result = eks_cluster._cluster_status_check(client, module, make_cluster(status=status))

        assert result is active
        wait.assert_called_once_with(client, module, "cluster_active")


class TestSecurityGroupIds:
    def test_none(self):
        assert eks_cluster._security_group_ids(make_module(), None, ["subnet-1"]) is None

    def test_ids_are_not_looked_up(self):
        module = make_module()

        assert eks_cluster._security_group_ids(module, ["sg-1", "sg-2"], ["subnet-1"]) == ["sg-1", "sg-2"]
        module.client.assert_not_called()

    def test_names_are_looked_up(self):
        module = make_module()
        groups = [dict(GroupName="web", GroupId="sg-web"), dict(GroupName="db", GroupId="sg-db")]

        with patch(f"{MOD}.describe_subnets", return_value=[dict(VpcId="vpc-1")]) as subnets, patch(
            f"{MOD}.describe_security_groups", return_value=groups
        ) as security_groups:
            result = eks_cluster._security_group_ids(module, ["db", "sg-1", "web"], ["subnet-1", "subnet-2"])

        assert result == ["sg-db", "sg-1", "sg-web"]
        module.client.assert_called_once_with("ec2")
        subnets.assert_called_once_with(module.client.return_value, SubnetIds=["subnet-1"])
        security_groups.assert_called_once_with(
            module.client.return_value,
            Filters=[dict(Name="vpc-id", Values=["vpc-1"]), dict(Name="group-name", Values=["db", "web"])],
        )

    def test_names_without_subnets_fail(self):
        module = make_module()

        with pytest.raises(AnsibleFailJson):
            eks_cluster._security_group_ids(module, ["web"], [])

        assert module.fail_json.call_args.kwargs["msg"] == "Cannot look up security groups web without subnets."

    def test_missing_subnet_fails(self):
        module = make_module()

        with patch(f"{MOD}.describe_subnets", return_value=[]):
            with pytest.raises(AnsibleFailJson):
                eks_cluster._security_group_ids(module, ["web"], ["subnet-1"])

        assert "subnet subnet-1 was not found" in module.fail_json.call_args.kwargs["msg"]

    def test_missing_name_fails(self):
        module = make_module()
        groups = [dict(GroupName="web", GroupId="sg-web")]

        with patch(f"{MOD}.describe_subnets", return_value=[dict(VpcId="vpc-1")]), patch(
            f"{MOD}.describe_security_groups", return_value=groups
        ):
            with pytest.raises(AnsibleFailJson):
                eks_cluster._security_group_ids(module, ["web", "db"], ["subnet-1"])

        assert module.fail_json.call_args.kwargs["msg"] == "Security groups db were not found in VPC vpc-1."


class TestImmutableProperties:
    def test_same_cluster_in_other_order_is_unchanged(self):
        params = default_params()

        assert eks_cluster._immutable_properties_to_update(params, make_cluster(), ["sg-1", "sg-2"]) == []

    def test_security_groups_not_set_are_not_compared(self):
        assert eks_cluster._immutable_properties_to_update(default_params(), make_cluster(), None) == []

    @pytest.mark.parametrize(
        ("overrides", "security_group_ids", "expected"),
        [
            pytest.param(dict(role_arn=ROLE + "2"), None, ["role_arn"], id="role"),
            pytest.param(dict(subnets=["subnet-1"]), None, ["subnets"], id="subnets"),
            pytest.param({}, ["sg-1"], ["security_groups"], id="security_groups"),
        ],
    )
    def test_changes_are_reported(self, overrides, security_group_ids, expected):
        params = default_params(**overrides)

        assert eks_cluster._immutable_properties_to_update(params, make_cluster(), security_group_ids) == expected


class TestVersionToUpdate:
    @pytest.mark.parametrize("version", [None, "1.32"])
    def test_unchanged(self, version):
        assert eks_cluster._version_to_update(make_module(version=version), make_cluster()) is None

    @pytest.mark.parametrize("version", ["1.33", "2.0", "latest"])
    def test_upgrade(self, version):
        assert eks_cluster._version_to_update(make_module(version=version), make_cluster()) == version

    def test_downgrade_fails(self):
        # YAML reads an unquoted 1.30 as 1.3.
        module = make_module(version="1.3")

        with pytest.raises(AnsibleFailJson):
            eks_cluster._version_to_update(module, make_cluster(version="1.30"))

        assert module.fail_json.call_args.kwargs["msg"] == (
            f"Cannot downgrade the Kubernetes version of EKS cluster {NAME} from 1.30 to 1.3."
        )


class TestCreateParams:
    def test_params(self):
        params = default_params(version="1.33", tags={"CostCenter": "1"})

        create = eks_cluster._create_params(params, ["sg-1"])

        assert create["roleArn"] == ROLE
        assert create["version"] == "1.33"
        assert create["resourcesVpcConfig"] == dict(subnetIds=["subnet-1", "subnet-2"], securityGroupIds=["sg-1"])
        assert create["tags"] == {"CostCenter": "1"}
        assert create["clientRequestToken"]

    def test_optional_params_left_out(self):
        create = eks_cluster._create_params(default_params(), None)

        assert "version" not in create
        assert "tags" not in create
        assert create["resourcesVpcConfig"] == dict(subnetIds=["subnet-1", "subnet-2"])


class TestEnsurePresent:
    def test_create_check_mode(self, client):
        module = make_module(check_mode=True)

        with patch(f"{MOD}.create_cluster") as create:
            result = eks_cluster._ensure_present(client, module, None)

        assert result == dict(changed=True, msg="Check mode: would have created EKS cluster.", cluster={})
        create.assert_not_called()

    def test_create(self, client):
        module = make_module(wait=True, security_groups=["sg-1"])

        with patch(f"{MOD}.create_cluster") as create, patch(f"{MOD}._wait_for_cluster_status") as wait, patch(
            f"{MOD}.describe_cluster", return_value=make_cluster()
        ):
            result = eks_cluster._ensure_present(client, module, None)

        assert create.call_args.args == (client, NAME)
        assert create.call_args.kwargs["resourcesVpcConfig"]["securityGroupIds"] == ["sg-1"]
        wait.assert_called_once_with(client, module, "cluster_active")
        assert result["changed"] is True
        assert result["msg"] == "EKS cluster created."
        assert result["cluster"]["arn"] == ARN

    def test_immutable_change_fails(self, client):
        module = make_module(subnets=["subnet-3"])

        with pytest.raises(AnsibleFailJson):
            eks_cluster._ensure_present(client, module, make_cluster())

        assert module.fail_json.call_args.kwargs["msg"] == (
            f"Cannot update subnets of EKS cluster {NAME}. Delete the cluster and create it again instead."
        )

    def test_up_to_date(self, client):
        module = make_module(version="1.32", security_groups=["sg-1", "sg-2"], tags={"CostCenter": "1"})

        with patch(f"{MOD}.describe_cluster") as describe, patch(f"{MOD}.update_cluster_version") as update:
            result = eks_cluster._ensure_present(client, module, make_cluster())

        assert result["changed"] is False
        assert result["msg"] == "EKS cluster is up to date."
        assert result["cluster"]["tags"] == {"CostCenter": "1"}
        describe.assert_not_called()
        update.assert_not_called()
        client.tag_resource.assert_not_called()

    def test_version_check_mode(self, client):
        module = make_module(check_mode=True, version="1.33")

        with patch(f"{MOD}.update_cluster_version") as update:
            result = eks_cluster._ensure_present(client, module, make_cluster())

        assert result["changed"] is True
        assert result["msg"] == "Check mode: would have updated the Kubernetes version of EKS cluster."
        assert result["cluster"]["version"] == "1.32"
        update.assert_not_called()

    def test_version_upgrade(self, client):
        module = make_module(wait=True, version="1.33")

        with patch(f"{MOD}.update_cluster_version", return_value=dict(id="1234")) as update, patch(
            f"{MOD}._wait_for_cluster_update"
        ) as wait, patch(f"{MOD}.describe_cluster", return_value=make_cluster(version="1.33")):
            result = eks_cluster._ensure_present(client, module, make_cluster())

        assert update.call_args.args == (client, NAME, "1.33")
        assert update.call_args.kwargs["clientRequestToken"]
        wait.assert_called_once_with(client, module, "1234")
        assert result["changed"] is True
        assert result["msg"] == "Updated the Kubernetes version of EKS cluster."
        assert result["cluster"]["version"] == "1.33"

    def test_tags_check_mode(self, client):
        module = make_module(check_mode=True, tags={"env": "test"})

        result = eks_cluster._ensure_present(client, module, make_cluster())

        assert result["changed"] is True
        assert result["msg"] == "Check mode: would have updated the tags of EKS cluster."
        client.tag_resource.assert_not_called()
        client.untag_resource.assert_not_called()

    def test_version_and_tags_updated(self, client):
        module = make_module(version="1.33", tags={"env": "test"})
        updated = make_cluster(version="1.33", tags={"env": "test"})

        with patch(f"{MOD}.update_cluster_version", return_value=dict(id="1234")), patch(
            f"{MOD}.describe_cluster", return_value=updated
        ):
            result = eks_cluster._ensure_present(client, module, make_cluster())

        client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["CostCenter"])
        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"env": "test"})
        assert result["changed"] is True
        assert result["msg"] == "Updated the Kubernetes version and tags of EKS cluster."
        assert result["cluster"]["tags"] == {"env": "test"}


class TestEnsureAbsent:
    def test_missing(self, client):
        result = eks_cluster._ensure_absent(client, make_module(state="absent"), None)

        assert result == dict(changed=False, msg="EKS cluster does not exist.", cluster={})

    def test_already_deleting_waits(self, client):
        module = make_module(state="absent", wait=True)

        with patch(f"{MOD}._wait_for_cluster_status") as wait, patch(f"{MOD}.delete_cluster") as delete:
            result = eks_cluster._ensure_absent(client, module, make_cluster(status="DELETING"))

        wait.assert_called_once_with(client, module, "cluster_deleted")
        delete.assert_not_called()
        assert result == dict(changed=False, msg="EKS cluster is already being deleted.", cluster={})

    def test_check_mode(self, client):
        module = make_module(state="absent", check_mode=True, wait=True)

        with patch(f"{MOD}.delete_cluster") as delete, patch(f"{MOD}._wait_for_cluster_status") as wait:
            result = eks_cluster._ensure_absent(client, module, make_cluster())

        assert result == dict(changed=True, msg="Check mode: would have deleted EKS cluster.", cluster={})
        delete.assert_not_called()
        wait.assert_not_called()

    @pytest.mark.parametrize("status", ["ACTIVE", "FAILED", "PENDING"])
    def test_delete(self, client, status):
        module = make_module(state="absent", wait=True)

        with patch(f"{MOD}.delete_cluster", return_value=True) as delete, patch(
            f"{MOD}._wait_for_cluster_status"
        ) as wait:
            result = eks_cluster._ensure_absent(client, module, make_cluster(status=status))

        delete.assert_called_once_with(client, NAME)
        wait.assert_called_once_with(client, module, "cluster_deleted")
        assert result == dict(changed=True, msg="EKS cluster deleted.", cluster={})

    @pytest.mark.parametrize("status", ["CREATING", "UPDATING"])
    def test_busy_cluster_is_waited_for(self, client, status):
        module = make_module(state="absent")

        with patch(f"{MOD}.delete_cluster", return_value=True), patch(f"{MOD}._wait_for_cluster_status") as wait:
            eks_cluster._ensure_absent(client, module, make_cluster(status=status))

        assert wait.call_args_list[0].args == (client, module, "cluster_active")
        assert wait.call_args_list[0].kwargs == dict(force=True)
        assert wait.call_args_list[1].args == (client, module, "cluster_deleted")

    def test_deleted_meanwhile(self, client):
        module = make_module(state="absent")

        with patch(f"{MOD}.delete_cluster", return_value=False):
            result = eks_cluster._ensure_absent(client, module, make_cluster())

        assert result == dict(changed=False, msg="EKS cluster does not exist.", cluster={})


class TestMain:
    @pytest.fixture(name="module")
    def fixture_module(self):
        module = make_module()
        with patch(f"{MOD}.AnsibleAWSModule", return_value=module):
            yield module

    @pytest.mark.parametrize(
        ("state", "ensure"),
        [
            pytest.param("present", "_ensure_present", id="present"),
            pytest.param("absent", "_ensure_absent", id="absent"),
        ],
    )
    def test_dispatches(self, module, state, ensure):
        module.params["state"] = state
        result = dict(changed=False, msg="ok", cluster={})

        with patch(f"{MOD}.describe_cluster", return_value=None), patch(
            f"{MOD}.{ensure}", return_value=result
        ) as ensure_mock:
            eks_cluster.main()

        ensure_mock.assert_called_once_with(module.client.return_value, module, None)
        module.exit_json.assert_called_once_with(**result)

    def test_aws_error(self, module):
        error = AnsibleEKSError(message="Failed to describe EKS cluster")

        with patch(f"{MOD}.describe_cluster", side_effect=error):
            with pytest.raises(AnsibleFailJson):
                eks_cluster.main()

        module.fail_json_aws_error.assert_called_once_with(error)

    def test_client_error(self, module):
        module.client.side_effect = botocore.exceptions.NoCredentialsError()

        with pytest.raises(AnsibleFailJson):
            eks_cluster.main()

        assert module.fail_json_aws.call_args.kwargs["msg"] == "Failed to connect to AWS."
