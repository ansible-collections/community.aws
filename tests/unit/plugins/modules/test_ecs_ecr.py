# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

import json
from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils.ecr import AnsibleEcrError
from ansible_collections.community.aws.plugins.modules import ecs_ecr

module_name = "ansible_collections.community.aws.plugins.modules.ecs_ecr"

NAME = "my-repo"
ACCOUNT = "123456789012"
KEY_ARN = f"arn:aws:kms:eu-west-1:{ACCOUNT}:key/1234abcd"
POLICY = {"Version": "2008-10-17", "Statement": [{"Sid": "s", "Action": ["ecr:b", "ecr:a"], "Effect": "Allow"}]}
LIFECYCLE = {"rules": [{"rulePriority": 1, "action": {"type": "expire"}}]}


class AnsibleExitJson(Exception):
    def __init__(self, kwargs):
        super().__init__()
        self.kwargs = kwargs


class AnsibleFailJson(AnsibleExitJson):
    pass


def _raise(exc_class):
    def raiser(**kwargs):
        raise exc_class(kwargs)

    return raiser


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = dict(
        name=NAME,
        registry_id=None,
        state="present",
        force_absent=False,
        force_set_policy=False,
        policy=None,
        image_tag_mutability="mutable",
        purge_policy=None,
        lifecycle_policy=None,
        purge_lifecycle_policy=None,
        scan_on_push=False,
        encryption_configuration=None,
        tags=None,
        purge_tags=True,
    )
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    return module


def _repo(**overrides):
    repo = dict(
        repositoryName=NAME,
        imageTagMutability="MUTABLE",
        imageScanningConfiguration={"scanOnPush": False},
        encryptionConfiguration={"encryptionType": "AES256"},
    )
    repo.update(overrides)
    return repo


# U2 — diff logic


def test_sort_lists_of_strings_sorts_only_string_lists():
    policy = {"Statement": [{"Action": ["b", "a"], "Mixed": ["b", 1], "Effect": "Allow"}]}

    assert ecs_ecr._sort_lists_of_strings(policy) == {
        "Statement": [{"Action": ["a", "b"], "Mixed": ["b", 1], "Effect": "Allow"}]
    }


def test_sort_lists_of_strings_without_statement():
    assert ecs_ecr._sort_lists_of_strings({"Version": "1"}) == {"Version": "1"}


@pytest.mark.parametrize(
    "current,desired,differs",
    [
        (None, {"encryptionType": "AES256"}, True),
        ({"encryptionType": "AES256"}, {"encryptionType": "AES256"}, False),
        ({"encryptionType": "AES256"}, {"encryptionType": "KMS", "kmsKey": KEY_ARN}, True),
        ({"encryptionType": "KMS", "kmsKey": KEY_ARN}, {"encryptionType": "KMS", "kmsKey": KEY_ARN}, False),
        ({"encryptionType": "KMS", "kmsKey": KEY_ARN}, {"encryptionType": "KMS"}, False),
        ({"encryptionType": "KMS", "kmsKey": KEY_ARN}, {"encryptionType": "KMS", "kmsKey": "1234abcd"}, False),
        ({"encryptionType": "KMS", "kmsKey": KEY_ARN}, {"encryptionType": "KMS", "kmsKey": "other"}, True),
        ({"encryptionType": "KMS", "kmsKey": KEY_ARN}, {"encryptionType": "KMS", "kmsKey": f"{KEY_ARN}9"}, True),
        ({"encryptionType": "KMS"}, {"encryptionType": "KMS", "kmsKey": KEY_ARN}, True),
    ],
)
@patch(module_name + ".get_kms_key_arn")
def test_encryption_differs(m_get_kms_key_arn, module, current, desired, differs):
    assert ecs_ecr._encryption_differs(module, current, desired) is differs
    m_get_kms_key_arn.assert_not_called()


@pytest.mark.parametrize(
    "alias,resolved,differs",
    [
        ("alias/my-key", KEY_ARN, False),
        (f"arn:aws:kms:eu-west-1:{ACCOUNT}:alias/my-key", KEY_ARN, False),
        ("alias/other-key", f"{KEY_ARN}9", True),
    ],
)
@patch(module_name + ".get_kms_key_arn")
def test_encryption_differs_resolves_alias(m_get_kms_key_arn, module, alias, resolved, differs):
    m_get_kms_key_arn.return_value = resolved
    current = {"encryptionType": "KMS", "kmsKey": KEY_ARN}

    assert ecs_ecr._encryption_differs(module, current, {"encryptionType": "KMS", "kmsKey": alias}) is differs
    m_get_kms_key_arn.assert_called_once_with(module.client.return_value, alias)
    module.client.assert_called_once_with("kms")


@pytest.mark.parametrize(
    "config,expected",
    [
        (None, None),
        ({"encryption_type": "AES256", "kms_key": None}, {"encryptionType": "AES256"}),
        ({"encryption_type": "KMS", "kms_key": "k"}, {"encryptionType": "KMS", "kmsKey": "k"}),
    ],
)
def test_desired_encryption(module, config, expected):
    module.params["encryption_configuration"] = config

    assert ecs_ecr._desired_encryption(module) == expected


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".update_image_tag_mutability")
def test_ensure_image_tag_mutability_change(m_update, module, check_mode):
    module.check_mode = check_mode
    module.params["image_tag_mutability"] = "immutable"
    repo = _repo()

    assert ecs_ecr._ensure_image_tag_mutability(None, module, repo) == "updated the image tag mutability to IMMUTABLE"
    assert repo["imageTagMutability"] == "IMMUTABLE"
    assert m_update.called is not check_mode


@patch(module_name + ".update_image_tag_mutability")
def test_ensure_image_tag_mutability_no_change(m_update, module):
    assert ecs_ecr._ensure_image_tag_mutability(None, module, _repo()) is None
    m_update.assert_not_called()


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".update_image_scanning_configuration")
def test_ensure_image_scanning_change(m_update, module, check_mode):
    module.check_mode = check_mode
    module.params["scan_on_push"] = True
    repo = _repo()

    assert ecs_ecr._ensure_image_scanning("client", module, repo) == "updated scan on push to True"
    assert repo["imageScanningConfiguration"] == {"scanOnPush": True}
    if check_mode:
        m_update.assert_not_called()
    else:
        m_update.assert_called_once_with("client", NAME, True, None)


@patch(module_name + ".update_image_scanning_configuration")
def test_ensure_image_scanning_no_change(m_update, module):
    assert ecs_ecr._ensure_image_scanning(None, module, _repo()) is None
    m_update.assert_not_called()


@pytest.mark.parametrize(
    "current,created,check_mode,expected_msg,deleted",
    [
        ("{}", False, False, "deleted the lifecycle policy", True),
        ("{}", False, True, "deleted the lifecycle policy", False),
        (None, False, False, None, False),
        ("{}", True, False, None, False),
    ],
)
@patch(module_name + ".delete_lifecycle_policy")
@patch(module_name + ".get_lifecycle_policy")
def test_ensure_lifecycle_policy_purge(m_get, m_delete, module, current, created, check_mode, expected_msg, deleted):
    module.check_mode = check_mode
    module.params["purge_lifecycle_policy"] = True
    m_get.return_value = current
    result = {}

    assert ecs_ecr._ensure_lifecycle_policy("client", module, result, None, created) == expected_msg
    assert result == {"lifecycle_policy": None}
    assert m_delete.called is deleted
    assert m_get.called is not created


@pytest.mark.parametrize(
    "current,created,check_mode,expected_msg,updated",
    [
        (None, False, False, "set the lifecycle policy", True),
        (None, False, True, "set the lifecycle policy", False),
        (json.dumps(LIFECYCLE), False, False, None, False),
        (json.dumps({"rules": []}), False, False, "set the lifecycle policy", True),
        (None, True, True, "set the lifecycle policy", False),
    ],
)
@patch(module_name + ".update_lifecycle_policy")
@patch(module_name + ".get_lifecycle_policy")
def test_ensure_lifecycle_policy_set(m_get, m_update, module, current, created, check_mode, expected_msg, updated):
    module.check_mode = check_mode
    module.params["lifecycle_policy"] = json.dumps(LIFECYCLE)
    m_get.return_value = current
    result = {}

    assert ecs_ecr._ensure_lifecycle_policy("client", module, result, LIFECYCLE, created) == expected_msg
    assert result == {"lifecycle_policy": LIFECYCLE}
    assert m_update.called is updated
    assert m_get.called is not created


@patch(module_name + ".get_lifecycle_policy")
def test_ensure_lifecycle_policy_not_requested(m_get, module):
    result = {}

    assert ecs_ecr._ensure_lifecycle_policy("client", module, result, None, False) is None
    assert result == {}
    m_get.assert_not_called()


@pytest.mark.parametrize(
    "current,created,check_mode,expected_msg,deleted",
    [
        ("{}", False, False, "deleted the repository policy", True),
        ("{}", False, True, "deleted the repository policy", False),
        (None, False, False, None, False),
        (None, True, False, None, False),
    ],
)
@patch(module_name + ".delete_repository_policy")
@patch(module_name + ".get_repository_policy")
def test_ensure_repository_policy_purge(m_get, m_delete, module, current, created, check_mode, expected_msg, deleted):
    module.check_mode = check_mode
    module.params["purge_policy"] = True
    m_get.return_value = current
    result = {}

    assert ecs_ecr._ensure_repository_policy("client", module, result, None, created) == expected_msg
    assert result == {"policy": None}
    assert m_delete.called is deleted


@pytest.mark.parametrize("current,expected_result", [(json.dumps(POLICY), {"policy": POLICY}), (None, {})])
@patch(module_name + ".get_repository_policy")
def test_ensure_repository_policy_returns_existing(m_get, module, current, expected_result):
    m_get.return_value = current
    result = {}

    assert ecs_ecr._ensure_repository_policy("client", module, result, None, False) is None
    assert result == expected_result


@pytest.mark.parametrize(
    "current,created,check_mode,force,expected_msg",
    [
        (None, False, False, False, "set the repository policy"),
        (None, False, False, True, "set the repository policy"),
        (None, True, True, False, "set the repository policy"),
        ('{"Version": "2008-10-17", "Statement": []}', False, True, False, "set the repository policy"),
        (json.dumps(POLICY), False, False, False, None),
    ],
)
@patch(module_name + ".update_repository_policy")
@patch(module_name + ".get_repository_policy")
def test_ensure_repository_policy_set(m_get, m_update, module, current, created, check_mode, force, expected_msg):
    module.check_mode = check_mode
    module.params["policy"] = json.dumps(POLICY)
    module.params["force_set_policy"] = force
    m_get.return_value = current
    result = {}
    desired = json.loads(json.dumps(POLICY))

    assert ecs_ecr._ensure_repository_policy("client", module, result, desired, created) == expected_msg
    assert result["policy"]["Statement"][0]["Action"] == ["ecr:a", "ecr:b"]
    assert m_get.called is not created
    if expected_msg and not check_mode:
        m_update.assert_called_once_with("client", NAME, json.dumps(POLICY), force, None)
    else:
        m_update.assert_not_called()


# U3 / U4 — state handling, check mode and failure paths


@pytest.mark.parametrize(
    "changes,check_mode,expected",
    [
        ([], False, f"No changes needed for repository {NAME}."),
        (
            ["created repository x", "set the repository policy"],
            False,
            "Created repository x, set the repository policy.",
        ),
        (["created repository x"], True, "Check mode: would have created repository x."),
    ],
)
def test_summarise(module, changes, check_mode, expected):
    module.check_mode = check_mode

    assert ecs_ecr._summarise(module, changes) == expected


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".create_repository")
def test_create_repository(m_create, module, check_mode):
    module.check_mode = check_mode
    module.params["scan_on_push"] = True
    m_create.return_value = {"repositoryArn": "arn"}
    expected_params = dict(
        repositoryName=NAME,
        imageTagMutability="MUTABLE",
        imageScanningConfiguration={"scanOnPush": True},
        encryptionConfiguration={"encryptionType": "AES256"},
    )

    repo = ecs_ecr._create_repository("client", module, None)

    if check_mode:
        assert repo == expected_params
        m_create.assert_not_called()
    else:
        assert repo == {"repositoryArn": "arn"}
        m_create.assert_called_once_with("client", **expected_params)


@patch(module_name + ".create_repository")
@patch(module_name + ".get_aws_account_id")
def test_create_repository_in_own_registry(m_account, m_create, module):
    module.params["registry_id"] = ACCOUNT
    m_account.return_value = ACCOUNT
    encryption = {"encryptionType": "KMS", "kmsKey": KEY_ARN}

    ecs_ecr._create_repository("client", module, encryption)

    kwargs = m_create.call_args.kwargs
    assert kwargs["registryId"] == ACCOUNT
    assert kwargs["encryptionConfiguration"] == encryption


@patch(module_name + ".create_repository")
@patch(module_name + ".get_aws_account_id")
def test_create_repository_in_other_registry_fails(m_account, m_create, module):
    module.params["registry_id"] = "999999999999"
    m_account.return_value = ACCOUNT

    with pytest.raises(AnsibleFailJson) as e:
        ecs_ecr._create_repository("client", module, None)

    assert e.value.kwargs["msg"] == (
        f"Cannot create repository in registry 999999999999. Would be created in {ACCOUNT} instead."
    )
    m_create.assert_not_called()


@pytest.mark.parametrize("option", ["policy", "lifecycle_policy"])
def test_parse_json_option_invalid(module, option):
    module.params[option] = "Ceci n'est pas une JSON"

    with pytest.raises(AnsibleFailJson) as e:
        ecs_ecr._parse_json_option(module, option)

    assert e.value.kwargs["msg"] == f"Could not parse {option}"
    assert e.value.kwargs[option] == "Ceci n'est pas une JSON"


def test_parse_json_option(module):
    module.params["policy"] = json.dumps(POLICY)

    assert ecs_ecr._parse_json_option(module, "policy") == POLICY
    assert ecs_ecr._parse_json_option(module, "lifecycle_policy") is None


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".get_repository")
@patch(module_name + ".get_repository_policy")
@patch(module_name + ".update_repository_policy")
@patch(module_name + ".create_repository")
def test_ensure_present_creates(m_create, m_update_policy, m_get_policy, m_get, module, check_mode):
    module.check_mode = check_mode
    module.params["policy"] = json.dumps(POLICY)
    m_create.return_value = _repo()
    m_get.return_value = _repo(repositoryArn="arn")

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, None, json.loads(json.dumps(POLICY)), None)

    result = e.value.kwargs
    assert result["changed"] is True
    assert result["created"] is True
    m_get_policy.assert_not_called()
    if check_mode:
        assert result["skipped"] is True
        assert result["msg"] == f"Check mode: would have created repository {NAME}, set the repository policy."
        m_update_policy.assert_not_called()
    else:
        assert "skipped" not in result
        assert result["msg"] == f"Created repository {NAME}, set the repository policy."
        assert result["repository"] == _repo(repositoryArn="arn")


@patch(module_name + ".get_repository")
@patch(module_name + ".get_repository_policy")
def test_ensure_present_no_change(m_get_policy, m_get, module):
    m_get_policy.return_value = None

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(), None, None)

    result = e.value.kwargs
    assert result == dict(
        changed=False,
        msg=f"No changes needed for repository {NAME}.",
        repository=_repo(),
        state="present",
        created=False,
    )
    m_get.assert_not_called()


@patch(module_name + ".get_repository_policy")
@patch(module_name + ".update_image_tag_mutability")
def test_ensure_present_updates_in_check_mode(m_update, m_get_policy, module):
    module.check_mode = True
    module.params["image_tag_mutability"] = "immutable"
    m_get_policy.return_value = None

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(), None, None)

    result = e.value.kwargs
    assert result["changed"] is True
    assert result["skipped"] is True
    assert result["msg"] == "Check mode: would have updated the image tag mutability to IMMUTABLE."
    assert result["repository"]["imageTagMutability"] == "IMMUTABLE"
    m_update.assert_not_called()


def test_ensure_present_encryption_change_fails(module):
    module.params["encryption_configuration"] = {"encryption_type": "KMS", "kms_key": KEY_ARN}

    with pytest.raises(AnsibleFailJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(), None, None)

    assert e.value.kwargs["msg"] == "Cannot modify repository encryption type"
    assert e.value.kwargs["changed"] is False


@patch(module_name + ".get_repository_policy")
def test_ensure_present_matching_encryption_is_idempotent(m_get_policy, module):
    module.params["encryption_configuration"] = {"encryption_type": "AES256", "kms_key": None}
    m_get_policy.return_value = None

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(), None, None)

    assert e.value.kwargs["changed"] is False


@pytest.mark.parametrize(
    "repo,check_mode,expected",
    [
        (None, False, dict(changed=False, msg=f"Repository {NAME} does not exist.")),
        (_repo(), True, dict(changed=True, skipped=True, msg=f"Check mode: would have deleted repository {NAME}.")),
        (_repo(), False, dict(changed=True, msg=f"Deleted repository {NAME}.")),
    ],
)
@pytest.mark.parametrize("force", [False, True])
@patch(module_name + ".delete_repository")
def test_ensure_absent(m_delete, module, repo, check_mode, expected, force):
    module.check_mode = check_mode
    module.params["state"] = "absent"
    module.params["force_absent"] = force

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_absent("client", module, repo)

    assert e.value.kwargs == dict(state="absent", created=False, name=NAME, repository={}, **expected)
    if repo and not check_mode:
        m_delete.assert_called_once_with("client", NAME, force, None)
    else:
        m_delete.assert_not_called()


@pytest.mark.parametrize("state,handler", [("present", "ensure_present"), ("absent", "ensure_absent")])
@patch(module_name + ".get_repository")
@patch(module_name + ".AnsibleAWSModule")
def test_main_dispatches_state(m_module_class, m_get, module, state, handler):
    module.params["state"] = state
    m_module_class.return_value = module
    m_get.return_value = None

    with patch(module_name + "." + handler) as m_handler:
        ecs_ecr.main()

    m_handler.assert_called_once()
    m_get.assert_called_once_with(module.client.return_value, NAME, None)


@patch(module_name + ".get_repository")
@patch(module_name + ".AnsibleAWSModule")
def test_main_fails_on_ansible_aws_error(m_module_class, m_get, module):
    m_module_class.return_value = module
    error = AnsibleEcrError(message="Failed to describe repository")
    m_get.side_effect = error

    ecs_ecr.main()

    module.fail_json_aws_error.assert_called_once_with(error)


@patch(module_name + ".AnsibleAWSModule")
def test_main_fails_on_client_error(m_module_class, module):
    m_module_class.return_value = module
    error = botocore.exceptions.NoCredentialsError()
    module.client.side_effect = error

    ecs_ecr.main()

    module.fail_json_aws.assert_called_once_with(error, msg="Failed to connect to AWS.")


# U5 — tags

ARN = f"arn:aws:ecr:eu-west-1:{ACCOUNT}:repository/{NAME}"


@patch(module_name + ".list_repository_tags")
def test_ensure_tags_not_requested(m_list, module):
    assert ecs_ecr._ensure_tags("client", module, _repo(repositoryArn=ARN), False) == (None, None)
    m_list.assert_not_called()


@patch(module_name + ".list_repository_tags")
def test_ensure_tags_on_create(m_list, module):
    module.params["tags"] = {"Env": "prod"}

    assert ecs_ecr._ensure_tags("client", module, _repo(), True) == (None, {"Env": "prod"})
    m_list.assert_not_called()


@pytest.mark.parametrize("current", [{"Env": "prod"}, None])
@patch(module_name + ".tag_repository")
@patch(module_name + ".untag_repository")
@patch(module_name + ".list_repository_tags")
def test_ensure_tags_no_change(m_list, m_untag, m_tag, module, current):
    module.params["tags"] = {"Env": "prod"} if current else {}
    m_list.return_value = current

    assert ecs_ecr._ensure_tags("client", module, _repo(repositoryArn=ARN), False) == (None, current or {})
    m_list.assert_called_once_with("client", ARN)
    m_untag.assert_not_called()
    m_tag.assert_not_called()


@pytest.mark.parametrize("check_mode", [False, True])
@pytest.mark.parametrize(
    "desired,purge,to_add,to_remove,expected",
    [
        ({"Env": "prod", "Team": "a"}, True, {"Team": "a"}, None, {"Env": "prod", "Team": "a"}),
        ({}, True, None, ["Env"], {}),
        ({"Env": "dev"}, True, {"Env": "dev"}, None, {"Env": "dev"}),
        ({"Team": "a"}, True, {"Team": "a"}, ["Env"], {"Team": "a"}),
        ({"Team": "a"}, False, {"Team": "a"}, None, {"Env": "prod", "Team": "a"}),
    ],
)
@patch(module_name + ".tag_repository")
@patch(module_name + ".untag_repository")
@patch(module_name + ".list_repository_tags")
def test_ensure_tags_change(m_list, m_untag, m_tag, module, check_mode, desired, purge, to_add, to_remove, expected):
    module.check_mode = check_mode
    module.params["tags"] = desired
    module.params["purge_tags"] = purge
    m_list.return_value = {"Env": "prod"}

    assert ecs_ecr._ensure_tags("client", module, _repo(repositoryArn=ARN), False) == ("updated the tags", expected)
    if check_mode or to_remove is None:
        m_untag.assert_not_called()
    else:
        m_untag.assert_called_once_with("client", ARN, to_remove)
    if check_mode or to_add is None:
        m_tag.assert_not_called()
    else:
        m_tag.assert_called_once_with("client", ARN, to_add)


@pytest.mark.parametrize("tags,expected", [({"Env": "prod"}, [{"Key": "Env", "Value": "prod"}]), ({}, None)])
@patch(module_name + ".create_repository")
def test_create_repository_with_tags(m_create, module, tags, expected):
    module.params["tags"] = tags

    ecs_ecr._create_repository("client", module, None)

    assert m_create.call_args.kwargs.get("tags") == expected


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".get_repository")
@patch(module_name + ".create_repository")
def test_ensure_present_creates_with_tags(m_create, m_get, module, check_mode):
    module.check_mode = check_mode
    module.params["tags"] = {"Env": "prod"}
    m_create.return_value = _repo(repositoryArn=ARN)
    m_get.return_value = _repo(repositoryArn=ARN)

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, None, None, None)

    result = e.value.kwargs
    assert result["changed"] is True
    assert result["repository"]["tags"] == {"Env": "prod"}


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + ".get_repository")
@patch(module_name + ".get_repository_policy")
@patch(module_name + ".tag_repository")
@patch(module_name + ".list_repository_tags")
def test_ensure_present_updates_tags(m_list, m_tag, m_get_policy, m_get, module, check_mode):
    module.check_mode = check_mode
    module.params["tags"] = {"Env": "prod"}
    m_list.return_value = {}
    m_get_policy.return_value = None
    m_get.return_value = _repo(repositoryArn=ARN)

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(repositoryArn=ARN), None, None)

    result = e.value.kwargs
    assert result["changed"] is True
    assert result["repository"]["tags"] == {"Env": "prod"}
    if check_mode:
        assert result["msg"] == "Check mode: would have updated the tags."
        m_tag.assert_not_called()
    else:
        assert result["msg"] == "Updated the tags."
        m_tag.assert_called_once_with("client", ARN, {"Env": "prod"})


@patch(module_name + ".get_repository_policy")
@patch(module_name + ".list_repository_tags")
def test_ensure_present_omits_tags_when_not_requested(m_list, m_get_policy, module):
    m_get_policy.return_value = None

    with pytest.raises(AnsibleExitJson) as e:
        ecs_ecr.ensure_present("client", module, _repo(repositoryArn=ARN), None, None)

    assert "tags" not in e.value.kwargs["repository"]
    m_list.assert_not_called()
