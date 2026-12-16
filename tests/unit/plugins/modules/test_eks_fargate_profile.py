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
from ansible_collections.community.aws.plugins.modules import eks_fargate_profile

MOD = "ansible_collections.community.aws.plugins.modules.eks_fargate_profile"

CLUSTER = "test-cluster"
NAME = "test-profile"
ROLE = "arn:aws:iam::123456789012:role/fargate"
ARN = f"arn:aws:eks:us-east-1:123456789012:fargateprofile/{CLUSTER}/{NAME}/abcd"


class AnsibleFailJson(Exception):
    """Raised by the mocked module.fail_json to halt execution like the real one does"""


def default_params(**overrides):
    params = dict(
        fargate_profile_name=NAME,
        cluster_name=CLUSTER,
        pod_execution_role_arn=ROLE,
        subnets=["subnet-1", "subnet-2"],
        selectors=[dict(namespace="default", labels={})],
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


def make_profile(**overrides):
    profile = dict(
        fargateProfileName=NAME,
        fargateProfileArn=ARN,
        clusterName=CLUSTER,
        podExecutionRoleArn=ROLE,
        subnets=["subnet-2", "subnet-1"],
        selectors=[dict(namespace="default")],
        status="ACTIVE",
        tags={"CostCenter": "1"},
        health=dict(issues=[]),
    )
    profile.update(overrides)
    return profile


def waiter_error(status=None, reason="Waiter encountered a terminal failure state"):
    last_response = {}
    if status:
        last_response = {
            "fargateProfile": dict(
                status=status, health=dict(issues=[dict(code="AccessDenied", message="Role cannot be assumed")])
            )
        }
    return botocore.exceptions.WaiterError(name="FargateProfileActive", reason=reason, last_response=last_response)


@pytest.fixture(name="client")
def fixture_client():
    return MagicMock()


class TestFormatFargateProfile:
    def test_none_is_empty(self):
        assert eks_fargate_profile._format_fargate_profile(None) == {}

    def test_keeps_tag_and_label_keys(self):
        profile = make_profile(selectors=[dict(namespace="web", labels={"appName": "Web"})])

        result = eks_fargate_profile._format_fargate_profile(profile)

        assert result["fargate_profile_arn"] == ARN
        assert result["tags"] == {"CostCenter": "1"}
        assert result["selectors"] == [dict(namespace="web", labels={"appName": "Web"})]
        assert result["health"] == dict(issues=[])

    def test_missing_tags_and_labels_are_empty(self):
        profile = make_profile(selectors=[dict(namespace="web")])
        del profile["tags"]

        result = eks_fargate_profile._format_fargate_profile(profile)

        assert result["tags"] == {}
        assert result["selectors"] == [dict(namespace="web", labels={})]


class TestImmutableProperties:
    def test_same_profile_in_other_order_is_unchanged(self):
        params = default_params(
            subnets=["subnet-1", "subnet-2"],
            selectors=[dict(namespace="b", labels={"x": "1"}), dict(namespace="a", labels={})],
        )
        profile = make_profile(selectors=[dict(namespace="a"), dict(namespace="b", labels={"x": "1"})])

        assert eks_fargate_profile._immutable_properties_to_update(params, profile) == []

    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            # An anagram of the ARN was not detected when the ARNs were compared as sets of characters.
            pytest.param(dict(pod_execution_role_arn=ROLE[:-7] + "etagraf"), ["pod_execution_role_arn"], id="role"),
            pytest.param(dict(subnets=["subnet-1"]), ["subnets"], id="subnets"),
            pytest.param(dict(selectors=[dict(namespace="default", labels={"a": "b"})]), ["selectors"], id="selectors"),
        ],
    )
    def test_changes_are_reported(self, overrides, expected):
        params = default_params(**overrides)

        assert eks_fargate_profile._immutable_properties_to_update(params, make_profile()) == expected


class TestCreateParams:
    def test_params(self):
        params = default_params(selectors=[dict(namespace="web", labels={"appName": "Web"})], tags={"CostCenter": "1"})

        create = eks_fargate_profile._create_params(params)

        assert create["podExecutionRoleArn"] == ROLE
        assert create["subnets"] == ["subnet-1", "subnet-2"]
        assert create["selectors"] == [dict(namespace="web", labels={"appName": "Web"})]
        assert create["tags"] == {"CostCenter": "1"}
        assert create["clientRequestToken"]

    def test_no_tags(self):
        assert "tags" not in eks_fargate_profile._create_params(default_params())


class TestWaitForFargateProfileStatus:
    def test_no_wait_does_not_call_waiter(self, client):
        module = make_module(wait=False)

        eks_fargate_profile._wait_for_fargate_profile_status(client, module, NAME, "fargate_profile_active")

        client.get_waiter.assert_not_called()

    @pytest.mark.parametrize(
        ("wait", "force"), [pytest.param(True, False, id="wait"), pytest.param(False, True, id="force")]
    )
    def test_waits(self, client, wait, force):
        module = make_module(wait=wait, wait_timeout=60)

        eks_fargate_profile._wait_for_fargate_profile_status(
            client, module, NAME, "fargate_profile_active", force=force
        )

        client.get_waiter.assert_called_once_with("fargate_profile_active")
        client.get_waiter.return_value.wait.assert_called_once_with(
            clusterName=CLUSTER, fargateProfileName=NAME, WaiterConfig=dict(Delay=10, MaxAttempts=7)
        )

    def test_failed_status_reports_reason(self, client):
        module = make_module(wait=True)
        client.get_waiter.return_value.wait.side_effect = waiter_error("CREATE_FAILED")

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile._wait_for_fargate_profile_status(client, module, NAME, "fargate_profile_active")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert msg.startswith(f"Failed waiting for Fargate profile {NAME} to be active")
        assert "Status: CREATE_FAILED." in msg
        assert "Health issues: AccessDenied: Role cannot be assumed." in msg

    def test_timeout_fails(self, client):
        module = make_module(wait=True)
        client.get_waiter.return_value.wait.side_effect = waiter_error(reason="Max attempts exceeded")

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile._wait_for_fargate_profile_status(client, module, NAME, "fargate_profile_deleted")

        msg = module.fail_json.call_args.kwargs["msg"]
        assert msg.startswith(f"Failed waiting for Fargate profile {NAME} to be deleted")
        assert "Max attempts exceeded" in msg


class TestWaitForOtherProfiles:
    def test_waits_on_creating_and_deleting(self, client):
        module = make_module(wait=False)
        profiles = {
            "creating": make_profile(status="CREATING"),
            "deleting": make_profile(status="DELETING"),
            "active": make_profile(status="ACTIVE"),
            "vanished": None,
        }

        with patch(f"{MOD}.list_fargate_profiles", return_value=list(profiles)), patch(
            f"{MOD}.describe_fargate_profile", side_effect=lambda _client, _cluster, name: profiles[name]
        ), patch(f"{MOD}._wait_for_fargate_profile_status") as wait:
            eks_fargate_profile._wait_for_other_profiles(client, module)

        assert [c.args[2:] for c in wait.call_args_list] == [
            ("creating", "fargate_profile_active"),
            ("deleting", "fargate_profile_deleted"),
        ]
        assert all(c.kwargs["force"] for c in wait.call_args_list)


class TestStatusCheck:
    def test_missing(self, client):
        assert eks_fargate_profile._fargate_profile_status_check(client, make_module(), None) is None

    @pytest.mark.parametrize("status", ["CREATING", "ACTIVE", "DELETING", "CREATE_FAILED", "DELETE_FAILED"])
    def test_absent_is_passed_through(self, client, status):
        profile = make_profile(status=status)

        assert (
            eks_fargate_profile._fargate_profile_status_check(client, make_module(state="absent"), profile) is profile
        )

    def test_active(self, client):
        profile = make_profile()

        assert eks_fargate_profile._fargate_profile_status_check(client, make_module(), profile) is profile

    def test_deleting_fails(self, client):
        module = make_module()
        profile = make_profile(status="DELETING")

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile._fargate_profile_status_check(client, module, profile)

        assert "is being deleted" in module.fail_json.call_args.kwargs["msg"]

    @pytest.mark.parametrize("status", ["CREATE_FAILED", "DELETE_FAILED"])
    def test_failed_fails(self, client, status):
        module = make_module()
        profile = make_profile(status=status, health=dict(issues=[dict(code="AccessDenied", message="denied")]))

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile._fargate_profile_status_check(client, module, profile)

        assert module.fail_json.call_args.kwargs["msg"] == (
            f"Fargate profile {NAME} is in status {status} (AccessDenied: denied). Delete it and create it again."
        )

    def test_creating_without_wait(self, client):
        profile = make_profile(status="CREATING")

        with patch(f"{MOD}._wait_for_fargate_profile_status") as wait:
            assert eks_fargate_profile._fargate_profile_status_check(client, make_module(), profile) is profile

        wait.assert_not_called()

    def test_creating_with_wait(self, client):
        module = make_module(wait=True)
        active = make_profile()

        with patch(f"{MOD}._wait_for_fargate_profile_status") as wait, patch(
            f"{MOD}.describe_fargate_profile", return_value=active
        ):
            result = eks_fargate_profile._fargate_profile_status_check(client, module, make_profile(status="CREATING"))

        assert result is active
        wait.assert_called_once_with(client, module, NAME, "fargate_profile_active")


class TestEnsurePresent:
    def test_create_check_mode(self, client):
        module = make_module(check_mode=True)

        with patch(f"{MOD}.create_fargate_profile") as create, patch(f"{MOD}.list_fargate_profiles") as list_profiles:
            result = eks_fargate_profile._ensure_present(client, module, None)

        assert result == dict(changed=True, msg="Check mode: would have created Fargate profile.", fargate_profile={})
        create.assert_not_called()
        list_profiles.assert_not_called()

    def test_create(self, client):
        module = make_module(wait=True)
        created = make_profile()

        with patch(f"{MOD}._wait_for_other_profiles") as wait_others, patch(
            f"{MOD}.create_fargate_profile"
        ) as create, patch(f"{MOD}._wait_for_fargate_profile_status") as wait, patch(
            f"{MOD}.describe_fargate_profile", return_value=created
        ):
            result = eks_fargate_profile._ensure_present(client, module, None)

        wait_others.assert_called_once_with(client, module)
        assert create.call_args.args == (client, CLUSTER, NAME)
        assert create.call_args.kwargs["podExecutionRoleArn"] == ROLE
        wait.assert_called_once_with(client, module, NAME, "fargate_profile_active")
        assert result["changed"] is True
        assert result["msg"] == "Fargate profile created."
        assert result["fargate_profile"]["fargate_profile_arn"] == ARN

    def test_immutable_change_fails(self, client):
        module = make_module(subnets=["subnet-3"])

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile._ensure_present(client, module, make_profile())

        assert module.fail_json.call_args.kwargs["msg"].startswith(f"Cannot update subnets of Fargate profile {NAME}.")

    def test_up_to_date(self, client):
        module = make_module(tags={"CostCenter": "1"})

        with patch(f"{MOD}.describe_fargate_profile") as describe:
            result = eks_fargate_profile._ensure_present(client, module, make_profile())

        assert result["changed"] is False
        assert result["msg"] == "Fargate profile is up to date."
        assert result["fargate_profile"]["tags"] == {"CostCenter": "1"}
        describe.assert_not_called()
        client.tag_resource.assert_not_called()

    def test_tags_check_mode(self, client):
        module = make_module(check_mode=True, tags={"env": "test"})

        result = eks_fargate_profile._ensure_present(client, module, make_profile())

        assert result["changed"] is True
        assert result["msg"] == "Check mode: would have updated the tags of Fargate profile."
        client.tag_resource.assert_not_called()
        client.untag_resource.assert_not_called()

    def test_tags_updated(self, client):
        module = make_module(tags={"env": "test"})
        updated = make_profile(tags={"env": "test"})

        with patch(f"{MOD}.describe_fargate_profile", return_value=updated):
            result = eks_fargate_profile._ensure_present(client, module, make_profile())

        client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["CostCenter"])
        client.tag_resource.assert_called_once_with(resourceArn=ARN, tags={"env": "test"})
        assert result["changed"] is True
        assert result["msg"] == "Fargate profile tags updated."
        assert result["fargate_profile"]["tags"] == {"env": "test"}


class TestEnsureAbsent:
    def test_missing(self, client):
        result = eks_fargate_profile._ensure_absent(client, make_module(state="absent"), None)

        assert result == dict(changed=False, msg="Fargate profile does not exist.", fargate_profile={})

    def test_already_deleting_waits(self, client):
        module = make_module(state="absent", wait=True)

        with patch(f"{MOD}._wait_for_fargate_profile_status") as wait, patch(f"{MOD}.delete_fargate_profile") as delete:
            result = eks_fargate_profile._ensure_absent(client, module, make_profile(status="DELETING"))

        wait.assert_called_once_with(client, module, NAME, "fargate_profile_deleted")
        delete.assert_not_called()
        assert result == dict(changed=False, msg="Fargate profile is already being deleted.", fargate_profile={})

    def test_check_mode(self, client):
        module = make_module(state="absent", check_mode=True)

        with patch(f"{MOD}.delete_fargate_profile") as delete, patch(f"{MOD}.list_fargate_profiles") as list_profiles:
            result = eks_fargate_profile._ensure_absent(client, module, make_profile())

        assert result == dict(changed=True, msg="Check mode: would have deleted Fargate profile.", fargate_profile={})
        delete.assert_not_called()
        list_profiles.assert_not_called()

    @pytest.mark.parametrize("status", ["ACTIVE", "CREATE_FAILED", "DELETE_FAILED"])
    def test_delete(self, client, status):
        module = make_module(state="absent", wait=True)

        with patch(f"{MOD}._wait_for_other_profiles") as wait_others, patch(
            f"{MOD}.delete_fargate_profile", return_value=True
        ) as delete, patch(f"{MOD}._wait_for_fargate_profile_status") as wait:
            result = eks_fargate_profile._ensure_absent(client, module, make_profile(status=status))

        wait_others.assert_called_once_with(client, module)
        delete.assert_called_once_with(client, CLUSTER, NAME)
        wait.assert_called_once_with(client, module, NAME, "fargate_profile_deleted")
        assert result == dict(changed=True, msg="Fargate profile deleted.", fargate_profile={})

    def test_deleted_meanwhile(self, client):
        module = make_module(state="absent")

        with patch(f"{MOD}._wait_for_other_profiles"), patch(f"{MOD}.delete_fargate_profile", return_value=False):
            result = eks_fargate_profile._ensure_absent(client, module, make_profile())

        assert result == dict(changed=False, msg="Fargate profile does not exist.", fargate_profile={})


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
        result = dict(changed=False, msg="ok", fargate_profile={})

        with patch(f"{MOD}.describe_fargate_profile", return_value=None), patch(
            f"{MOD}.{ensure}", return_value=result
        ) as ensure_mock:
            eks_fargate_profile.main()

        ensure_mock.assert_called_once_with(module.client.return_value, module, None)
        module.exit_json.assert_called_once_with(**result)

    def test_aws_error(self, module):
        error = AnsibleEKSError(message="Failed to describe Fargate profile")

        with patch(f"{MOD}.describe_fargate_profile", side_effect=error):
            with pytest.raises(AnsibleFailJson):
                eks_fargate_profile.main()

        module.fail_json_aws_error.assert_called_once_with(error)

    def test_client_error(self, module):
        module.client.side_effect = botocore.exceptions.NoCredentialsError()

        with pytest.raises(AnsibleFailJson):
            eks_fargate_profile.main()

        assert module.fail_json_aws.call_args.kwargs["msg"] == "Failed to connect to AWS."
