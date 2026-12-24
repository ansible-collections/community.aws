# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import call
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.modules import ecs_taskdefinition

module_name = "ansible_collections.community.aws.plugins.modules.ecs_taskdefinition"

FAMILY = "my-family"
ARN_PREFIX = "arn:aws:ecs:us-east-1:123456789012:task-definition/my-family"
ROLE_ARN = "arn:aws:iam::123456789012:role/my-role"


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


def _arn(revision):
    return f"{ARN_PREFIX}:{revision}"


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = dict(
        state="present",
        arn=None,
        family=FAMILY,
        revision=None,
        force_create=False,
        containers=[dict(name="web", image="nginx", memory=128)],
        network_mode="bridge",
        task_role_arn="",
        execution_role_arn="",
        volumes=None,
        launch_type=None,
        cpu=None,
        memory=None,
        placement_constraints=None,
        runtime_platform=None,
        tags=None,
        purge_tags=True,
        delete=False,
        wait=False,
        wait_timeout=600,
    )
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    return module


def _container(**overrides):
    """A container definition as DescribeTaskDefinition returns it."""
    container = dict(
        name="web",
        image="nginx",
        cpu=0,
        memory=128,
        portMappings=[],
        essential=True,
        environment=[],
        mountPoints=[],
        volumesFrom=[],
        systemControls=[],
    )
    container.update(overrides)
    return container


def _task_definition(revision=1, **overrides):
    task_definition = dict(
        taskDefinitionArn=_arn(revision),
        family=FAMILY,
        revision=revision,
        status="ACTIVE",
        containerDefinitions=[_container()],
        networkMode="bridge",
        volumes=[],
        placementConstraints=[],
        compatibilities=["EC2"],
        tags={},
    )
    task_definition.update(overrides)
    return task_definition


def _run(func, *args):
    with pytest.raises(AnsibleExitJson) as exc:
        func(*args)
    return exc.value.kwargs


def _fail(func, *args, **kwargs):
    with pytest.raises(AnsibleFailJson) as exc:
        func(*args, **kwargs)
    return exc.value.kwargs


# Comparison


@pytest.mark.parametrize(
    "requested,existing,expected",
    [
        ("a", "a", True),
        ("a", "b", False),
        (None, None, True),
        (None, "", True),
        (False, False, True),
        (False, True, False),
        (0, None, True),
        ({"a": 1}, {"a": 1, "b": [], "c": 0}, True),
        ({"a": 1}, {"a": 1, "b": "set"}, False),
        ({}, None, True),
        ({"a": 1}, None, False),
        ([], None, True),
        ([{"a": 1}, {"b": 2}], [{"b": 2}, {"a": 1}], True),
        ([{"a": 1}, {"a": 1}], [{"a": 1}, {"a": 2}], False),
        ([{"a": 1}], [{"a": 1}, {"b": 2}], False),
        # A differing list element used to be ignored (R2).
        ([{"name": "X", "value": "2"}], [{"name": "X", "value": "1"}], False),
        (["sh", "-c"], ["sh", "-c"], True),
        (["sh", "-c"], ["-c", "sh"], False),
        ({"options": {"max-size": "10m"}}, {"options": {"max-size": "10m", "max-file": "3"}}, False),
    ],
)
def test_values_match(requested, existing, expected):
    assert ecs_taskdefinition.values_match(requested, existing) is expected


@pytest.mark.parametrize(
    "network_mode,expected_host_port",
    [("awsvpc", 80), ("host", 80), ("bridge", 0), ("default", 0)],
)
def test_with_api_defaults_port_mappings(network_mode, expected_host_port):
    containers = [dict(name="web", portMappings=[dict(containerPort=80)])]

    result = ecs_taskdefinition.with_api_defaults(containers, network_mode)

    assert result[0]["portMappings"] == [dict(containerPort=80, hostPort=expected_host_port, protocol="tcp")]
    assert result[0]["essential"] is True
    assert containers == [dict(name="web", portMappings=[dict(containerPort=80)])]


def test_with_api_defaults_keeps_explicit_values():
    containers = [
        dict(
            essential=False,
            portMappings=[dict(containerPort=80, hostPort=8080, protocol="udp")],
            healthCheck=dict(command=["CMD", "true"], interval=10),
        )
    ]

    result = ecs_taskdefinition.with_api_defaults(containers, "bridge")

    assert result[0]["essential"] is False
    assert result[0]["portMappings"] == [dict(containerPort=80, hostPort=8080, protocol="udp")]
    assert result[0]["healthCheck"] == dict(command=["CMD", "true"], interval=10, timeout=5, retries=3)


def test_normalise_containers_converts_numbers():
    containers = [
        dict(
            cpu="10",
            memory="128",
            memoryReservation=None,
            portMappings=[dict(containerPort="80", hostPort="8080")],
            linuxParameters=dict(maxSwap="0", swappiness="10", tmpfs=[dict(size="64", containerPath="/tmp")]),
            ulimits=[dict(name="nofile", softLimit="1024", hardLimit="2048")],
        )
    ]

    result = ecs_taskdefinition.normalise_containers(containers)

    assert result == [
        dict(
            cpu=10,
            memory=128,
            memoryReservation=None,
            portMappings=[dict(containerPort=80, hostPort=8080)],
            linuxParameters=dict(maxSwap=0, swappiness=10, tmpfs=[dict(size=64, containerPath="/tmp")]),
            ulimits=[dict(name="nofile", softLimit=1024, hardLimit=2048)],
        )
    ]
    assert containers[0]["cpu"] == "10"


@pytest.mark.parametrize(
    "value,unit,expected",
    [
        (None, "vCPU", None),
        ("256", "vCPU", "256"),
        ("0.25 vCPU", "vCPU", "256"),
        ("1 vcpu", "vCPU", "1024"),
        ("1GB", "GB", "1024"),
        ("0.5 GB", "GB", "512"),
        (" 2048 ", "GB", "2048"),
    ],
)
def test_normalise_size(value, unit, expected):
    assert ecs_taskdefinition.normalise_size(value, unit) == expected


@pytest.mark.parametrize(
    "requested,existing,expected",
    [
        ("", None, True),
        ("", ROLE_ARN, False),
        (ROLE_ARN, ROLE_ARN, True),
        ("my-role", ROLE_ARN, True),
        ("other-role", ROLE_ARN, False),
        ("arn:aws:iam::123456789012:role/other", ROLE_ARN, False),
        (ROLE_ARN, None, False),
    ],
)
def test_role_matches(requested, existing, expected):
    assert ecs_taskdefinition.role_matches(requested, existing) is expected


def test_task_definition_matches_aws_response(module):
    module.params.update(
        network_mode="awsvpc",
        launch_type="FARGATE",
        cpu="0.25 vCPU",
        memory="0.5GB",
        execution_role_arn="my-role",
        containers=[
            dict(
                name="web",
                image="nginx",
                memory=128,
                portMappings=[dict(containerPort=8080)],
                healthCheck=dict(command=["CMD-SHELL", "true"]),
                secrets=[dict(name="S", valueFrom="arn:aws:ssm:us-east-1:123456789012:parameter/s")],
            )
        ],
        volumes=[dict(name="v")],
    )
    existing = _task_definition(
        networkMode="awsvpc",
        requiresCompatibilities=["FARGATE"],
        cpu="256",
        memory="512",
        executionRoleArn=ROLE_ARN,
        volumes=[dict(name="v", host={})],
        containerDefinitions=[
            _container(
                portMappings=[dict(containerPort=8080, hostPort=8080, protocol="tcp")],
                healthCheck=dict(command=["CMD-SHELL", "true"], interval=30, timeout=5, retries=3),
                secrets=[dict(name="S", valueFrom="arn:aws:ssm:us-east-1:123456789012:parameter/s")],
            )
        ],
    )
    containers = ecs_taskdefinition.normalise_containers(module.params["containers"])

    assert ecs_taskdefinition.task_definition_matches(module, containers, existing) is True


@pytest.mark.parametrize(
    "params,existing",
    [
        (dict(), dict(status="INACTIVE")),
        (dict(task_role_arn=ROLE_ARN), dict()),
        (dict(execution_role_arn=ROLE_ARN), dict()),
        (dict(network_mode="host"), dict()),
        (dict(network_mode="default"), dict()),
        (dict(launch_type="EC2"), dict()),
        (dict(), dict(requiresCompatibilities=["EC2"])),
        (dict(cpu="512"), dict()),
        (dict(memory="1GB"), dict(memory="512")),
        (dict(placement_constraints=[dict(type="memberOf", expression="x")]), dict()),
        (dict(runtime_platform=dict(cpuArchitecture="ARM64", operatingSystemFamily=None)), dict()),
        # A revision registered with the old runtime_platform default no longer matches (D6).
        (dict(), dict(runtimePlatform=dict(cpuArchitecture="X86_64", operatingSystemFamily="LINUX"))),
        (dict(volumes=[dict(name="v")]), dict()),
        (dict(containers=[dict(name="web", image="nginx:2", memory=128)]), dict()),
    ],
)
def test_task_definition_matches_detects_differences(module, params, existing):
    module.params.update(params)
    containers = ecs_taskdefinition.normalise_containers(module.params["containers"])
    task_definition = _task_definition(**existing)

    assert ecs_taskdefinition.task_definition_matches(module, containers, task_definition) is False


# Validation


@pytest.mark.parametrize(
    "params,container,msg",
    [
        (dict(containers=[]), None, "a list of containers must be specified"),
        (dict(launch_type="FARGATE"), None, "To use FARGATE launch type, network_mode must be awsvpc"),
        (
            dict(launch_type="FARGATE", network_mode="awsvpc", placement_constraints=[dict(type="distinctInstance")]),
            None,
            "Task placement constraints are not supported for tasks run on Fargate",
        ),
        (dict(network_mode="awsvpc"), dict(links=["db"]), "links parameter is not supported"),
        (dict(network_mode="awsvpc"), dict(hostname="web"), "hostname parameter is not supported"),
        (dict(network_mode="awsvpc"), dict(extraHosts=[dict(hostname="a")]), "extraHosts parameter is not supported"),
        (
            dict(network_mode="awsvpc"),
            dict(portMappings=[dict(containerPort=80, hostPort=0)]),
            "host port must be set to the same as container port",
        ),
        (dict(), dict(environmentFiles=[dict(type="http", value="x")]), "only supported value for environmentFiles"),
        # devices used to be reported only when maxSwap was set.
        (
            dict(launch_type="FARGATE", network_mode="awsvpc", cpu="256", memory="512"),
            dict(linuxParameters=dict(devices=[])),
            "devices parameter is not supported with the FARGATE launch type.",
        ),
        (
            dict(launch_type="FARGATE", network_mode="awsvpc", cpu="256", memory="512"),
            dict(linuxParameters=dict(tmpfs=[])),
            "tmpfs parameter is not supported with the FARGATE launch type.",
        ),
        (dict(), dict(linuxParameters=dict(maxSwap=-1)), "Accepted values for maxSwap"),
        (dict(), dict(linuxParameters=dict(swappiness=101)), "Accepted values for swappiness"),
    ],
)
def test_validate_present_params_fails(module, params, container, msg):
    module.params.update(params)
    if container is not None:
        module.params["containers"] = [dict(name="web", **container)]

    result = _fail(ecs_taskdefinition._validate_present_params, module)

    assert msg in result["msg"]
    assert result["changed"] is False
    assert result["taskdefinition"] == {}


def test_validate_present_params_accepts_valid_awsvpc(module):
    module.params["network_mode"] = "awsvpc"
    module.params["containers"] = [dict(name="web", portMappings=[dict(containerPort=80, hostPort=80)])]

    assert ecs_taskdefinition._validate_present_params(module) is None


# Lookup


@patch(module_name + ".list_task_definition_arns")
def test_family_revisions_covers_every_status(m_list):
    m_list.side_effect = [[_arn(3)], [_arn(1), _arn(2)], [_arn(5)]]

    assert ecs_taskdefinition.family_revisions(MagicMock(), FAMILY) == [1, 2, 3, 5]
    assert [c.args[2] for c in m_list.call_args_list] == ["ACTIVE", "INACTIVE", "DELETE_IN_PROGRESS"]


@patch(module_name + ".get_task_definition")
def test_find_pinned_revision_existing(m_get, module):
    module.params["revision"] = 2
    m_get.return_value = _task_definition(2)

    assert ecs_taskdefinition._find_pinned_revision(MagicMock(), module) == _task_definition(2)
    assert m_get.call_args.args[1] == f"{FAMILY}:2"


@patch(module_name + ".get_task_definition")
def test_find_pinned_revision_inactive_fails(m_get, module):
    module.params["revision"] = 2
    m_get.return_value = _task_definition(2, status="INACTIVE")

    result = _fail(ecs_taskdefinition._find_pinned_revision, MagicMock(), module)

    assert result["msg"] == f"A task in family '{FAMILY}' already exists for revision 2, but it is INACTIVE"


@pytest.mark.parametrize("revisions,revision", [([], 1), ([1, 2], 3), ([1, 4], 5)])
@patch(module_name + ".family_revisions")
@patch(module_name + ".get_task_definition", return_value=None)
def test_find_pinned_revision_next(m_get, m_revisions, module, revisions, revision):
    module.params["revision"] = revision
    m_revisions.return_value = revisions

    assert ecs_taskdefinition._find_pinned_revision(MagicMock(), module) is None


@pytest.mark.parametrize("revisions,expected", [([], 1), ([1, 2], 3)])
@patch(module_name + ".family_revisions")
@patch(module_name + ".get_task_definition", return_value=None)
def test_find_pinned_revision_wrong_next_fails(m_get, m_revisions, module, revisions, expected):
    module.params["revision"] = 7
    m_revisions.return_value = revisions

    result = _fail(ecs_taskdefinition._find_pinned_revision, MagicMock(), module)

    assert result["msg"] == f"You have specified a revision of 7 but a created revision would be {expected}"


@patch(module_name + ".get_task_definition")
@patch(module_name + ".list_task_definition_arns")
def test_find_matching_revision_returns_newest_match(m_list, m_get, module):
    m_list.return_value = [_arn(3), _arn(2), _arn(1)]
    m_get.side_effect = [_task_definition(3, networkMode="host"), _task_definition(2), _task_definition(1)]
    containers = ecs_taskdefinition.normalise_containers(module.params["containers"])

    assert ecs_taskdefinition._find_matching_revision(MagicMock(), module, containers)["revision"] == 2
    m_list.assert_called_once_with(m_list.call_args.args[0], FAMILY, "ACTIVE", sort="DESC")
    assert m_get.call_count == 2


@patch(module_name + ".get_task_definition", return_value=None)
@patch(module_name + ".list_task_definition_arns", return_value=[_arn(1)])
def test_find_matching_revision_none(m_list, m_get, module):
    assert ecs_taskdefinition._find_matching_revision(MagicMock(), module, []) is None


# state=present


def test_register_params_minimal(module):
    params = ecs_taskdefinition._register_params(module, module.params["containers"])

    # runtimePlatform is no longer sent by default (D6, PR #2001).
    assert params == dict(family=FAMILY, containerDefinitions=module.params["containers"], networkMode="bridge")


def test_register_params_full(module):
    module.params.update(
        network_mode="default",
        launch_type="EC2",
        task_role_arn=ROLE_ARN,
        execution_role_arn=ROLE_ARN,
        cpu="256",
        memory="512",
        volumes=[dict(name="v")],
        placement_constraints=[dict(type="distinctInstance", expression=None)],
        runtime_platform=dict(cpuArchitecture="ARM64", operatingSystemFamily=None),
    )

    params = ecs_taskdefinition._register_params(module, [])

    assert params == dict(
        family=FAMILY,
        containerDefinitions=[],
        taskRoleArn=ROLE_ARN,
        executionRoleArn=ROLE_ARN,
        cpu="256",
        memory="512",
        volumes=[dict(name="v")],
        placementConstraints=[dict(type="distinctInstance")],
        runtimePlatform=dict(cpuArchitecture="ARM64"),
        requiresCompatibilities=["EC2"],
    )


@patch(module_name + ".ensure_ecs_tags", return_value=(False, {}))
@patch(module_name + "._find_matching_revision")
def test_ensure_present_no_change(m_find, m_tags, module):
    m_find.return_value = _task_definition(2)

    result = _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    assert result["changed"] is False
    assert result["msg"] == f"No changes needed for task definition {FAMILY}:2."
    assert result["taskdefinition"]["revision"] == 2


@pytest.mark.parametrize(
    "check_mode,msg",
    [
        (False, f"Updated the tags of task definition {FAMILY}:2."),
        (True, f"Check mode: would have updated the tags of task definition {FAMILY}:2."),
    ],
)
@patch(module_name + ".register_task_definition")
@patch(module_name + ".ensure_ecs_tags", return_value=(True, {"Env": "prod"}))
@patch(module_name + "._find_matching_revision")
def test_ensure_present_updates_tags_of_matching_revision(m_find, m_tags, m_register, module, check_mode, msg):
    module.check_mode = check_mode
    module.params["tags"] = {"Env": "prod"}
    m_find.return_value = _task_definition(2)
    client = MagicMock()

    result = _run(ecs_taskdefinition.ensure_present, client, module)

    assert result["changed"] is True
    assert result["msg"] == msg
    assert result["taskdefinition"]["tags"] == {"Env": "prod"}
    m_tags.assert_called_once_with(client, _arn(2), {}, {"Env": "prod"}, True, check_mode)
    m_register.assert_not_called()


@patch(module_name + ".register_task_definition")
@patch(module_name + "._find_matching_revision", return_value=None)
def test_ensure_present_registers(m_find, m_register, module):
    module.params["tags"] = {"Env": "prod"}
    module.params["containers"] = [dict(name="web", image="nginx", memory="128")]
    m_register.return_value = _task_definition(3)

    result = _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    assert result["changed"] is True
    assert result["msg"] == f"Registered task definition {FAMILY}:3."
    assert m_register.call_args.kwargs["tags"] == [{"key": "Env", "value": "prod"}]
    assert m_register.call_args.kwargs["containerDefinitions"] == [dict(name="web", image="nginx", memory=128)]


@patch(module_name + ".register_task_definition")
@patch(module_name + "._find_matching_revision", return_value=None)
def test_ensure_present_check_mode(m_find, m_register, module):
    module.check_mode = True
    module.params["tags"] = {"Env": "prod"}

    result = _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    assert result["changed"] is True
    assert result["msg"] == f"Check mode: would have registered task definition {FAMILY}."
    assert result["taskdefinition"]["tags"] == {"Env": "prod"}
    m_register.assert_not_called()


@patch(module_name + ".register_task_definition", return_value=_task_definition(4))
@patch(module_name + "._find_matching_revision")
def test_ensure_present_force_create_skips_matching(m_find, m_register, module):
    module.params["force_create"] = True

    result = _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    assert result["changed"] is True
    m_find.assert_not_called()


@patch(module_name + ".register_task_definition", return_value=_task_definition(4))
@patch(module_name + "._find_pinned_revision", return_value=None)
def test_ensure_present_pinned_revision_warns_on_mismatch(m_find, m_register, module):
    module.params["revision"] = 3

    _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    module.warn.assert_called_once_with("Requested revision 3, but AWS registered revision 4.")


@patch(module_name + ".ensure_ecs_tags", return_value=(False, {}))
@patch(module_name + "._find_pinned_revision", return_value=_task_definition(3))
def test_ensure_present_pinned_revision_existing(m_find, m_tags, module):
    module.params["revision"] = 3

    result = _run(ecs_taskdefinition.ensure_present, MagicMock(), module)

    assert result["changed"] is False
    assert result["taskdefinition"]["revision"] == 3


# state=absent, one revision


@pytest.fixture(name="absent_module")
def fixture_absent_module(module):
    module.params.update(state="absent", containers=None, revision=1)
    return module


@patch(module_name + ".get_task_definition", return_value=None)
def test_remove_revision_missing(m_get, absent_module):
    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert result == dict(changed=False, msg=f"Task definition {FAMILY}:1 does not exist.", taskdefinition={})


@patch(module_name + ".get_task_definition", return_value=None)
def test_remove_revision_uses_arn(m_get, absent_module):
    absent_module.params.update(arn=_arn(5), family=None, revision=None)

    _run(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert m_get.call_args.args[1] == _arn(5)


@pytest.mark.parametrize(
    "check_mode,delete,status,verbs",
    [
        (False, False, "ACTIVE", "Deregistered"),
        (True, False, "ACTIVE", "Check mode: would have deregistered"),
        (False, True, "ACTIVE", "Deregistered and deleted"),
        (True, True, "ACTIVE", "Check mode: would have deregistered and deleted"),
        (False, True, "INACTIVE", "Deleted"),
    ],
)
@patch(module_name + "._wait_for_deletion")
@patch(module_name + ".delete_task_definitions")
@patch(module_name + ".deregister_task_definition")
@patch(module_name + ".get_task_definition")
def test_remove_revision_changes(
    m_get, m_deregister, m_delete, m_wait, absent_module, check_mode, delete, status, verbs
):
    absent_module.check_mode = check_mode
    absent_module.params["delete"] = delete
    m_get.return_value = _task_definition(1, status=status, tags={"Env": "prod"})
    m_deregister.return_value = _task_definition(1, status="INACTIVE")
    m_delete.return_value = dict(taskDefinitions=[_task_definition(1, status="DELETE_IN_PROGRESS")], failures=[])

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert result["changed"] is True
    assert result["msg"] == f"{verbs} task definition {FAMILY}:1."
    assert result["taskdefinition"]["tags"] == {"Env": "prod"}
    assert m_deregister.called is (status == "ACTIVE" and not check_mode)
    assert m_delete.called is (delete and not check_mode)
    assert m_wait.called is (delete and not check_mode)
    if delete and not check_mode:
        assert result["taskdefinition"]["status"] == "DELETE_IN_PROGRESS"


@patch(module_name + ".deregister_task_definition")
@patch(module_name + ".get_task_definition", return_value=_task_definition(1, status="INACTIVE"))
def test_remove_revision_already_inactive(m_get, m_deregister, absent_module):
    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert result["changed"] is False
    assert result["msg"] == f"Task definition {FAMILY}:1 is already INACTIVE."
    m_deregister.assert_not_called()


@patch(module_name + "._wait_for_deletion")
@patch(module_name + ".delete_task_definitions")
@patch(module_name + ".get_task_definition", return_value=_task_definition(1, status="DELETE_IN_PROGRESS"))
def test_remove_revision_already_being_deleted(m_get, m_delete, m_wait, absent_module):
    absent_module.params["delete"] = True

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert result["changed"] is False
    assert result["msg"] == f"Task definition {FAMILY}:1 is already being deleted."
    m_delete.assert_not_called()
    assert m_wait.call_args.args[2] == [_arn(1)]


@patch(module_name + ".delete_task_definitions")
@patch(module_name + ".get_task_definition", return_value=_task_definition(1, status="INACTIVE"))
def test_remove_revision_delete_failure(m_get, m_delete, absent_module):
    absent_module.params["delete"] = True
    m_delete.return_value = dict(taskDefinitions=[], failures=[dict(arn=_arn(1), reason="still ACTIVE")])

    result = _fail(ecs_taskdefinition.ensure_absent, MagicMock(), absent_module)

    assert result["msg"] == f"Failed to delete task definitions: {_arn(1)}: still ACTIVE"
    assert result["changed"] is True


# state=absent, whole family


@pytest.fixture(name="family_module")
def fixture_family_module(module):
    module.params.update(state="absent", containers=None)
    return module


def _list_by_status(active=(), inactive=(), in_progress=()):
    by_status = dict(ACTIVE=list(active), INACTIVE=list(inactive), DELETE_IN_PROGRESS=list(in_progress))
    return lambda client, family, status: by_status[status]


@patch(module_name + "._wait_for_deletion")
@patch(module_name + ".delete_task_definitions")
@patch(module_name + ".deregister_task_definition")
@patch(module_name + ".list_task_definition_arns")
def test_remove_family_deregisters_active(m_list, m_deregister, m_delete, m_wait, family_module):
    m_list.side_effect = _list_by_status(active=[_arn(1), _arn(2)], inactive=[_arn(0)])
    m_deregister.side_effect = [_task_definition(1, status="INACTIVE"), _task_definition(2, status="INACTIVE")]

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), family_module)

    assert result["changed"] is True
    assert result["msg"] == f"Deregistered 2 revision(s) of task definition family {FAMILY}."
    assert result["taskdefinition"] == {}
    assert [td["revision"] for td in result["taskdefinitions"]] == [1, 2]
    m_delete.assert_not_called()


@patch(module_name + "._wait_for_deletion")
@patch(module_name + ".delete_task_definitions")
@patch(module_name + ".deregister_task_definition")
@patch(module_name + ".list_task_definition_arns")
def test_remove_family_deletes_in_batches(m_list, m_deregister, m_delete, m_wait, family_module):
    family_module.params.update(delete=True, wait=True)
    inactive = [_arn(revision) for revision in range(2, 13)]
    m_list.side_effect = _list_by_status(active=[_arn(1)], inactive=inactive, in_progress=[_arn(0)])
    m_delete.side_effect = lambda client, arns: dict(
        taskDefinitions=[dict(taskDefinitionArn=arn, status="DELETE_IN_PROGRESS") for arn in arns], failures=[]
    )

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), family_module)

    assert result["msg"] == f"Deregistered 1 and deleted 12 revision(s) of task definition family {FAMILY}."
    assert [len(c.args[1]) for c in m_delete.call_args_list] == [10, 2]
    assert len(result["taskdefinitions"]) == 12
    assert m_wait.call_args.args[2] == [_arn(1)] + inactive + [_arn(0)]


@patch(module_name + ".deregister_task_definition")
@patch(module_name + ".list_task_definition_arns")
def test_remove_family_check_mode(m_list, m_deregister, family_module):
    family_module.check_mode = True
    family_module.params["delete"] = True
    m_list.side_effect = _list_by_status(active=[_arn(2)], inactive=[_arn(1)])

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), family_module)

    assert result["changed"] is True
    assert result["msg"] == (
        f"Check mode: would have deregistered 1 and deleted 2 revision(s) of task definition family {FAMILY}."
    )
    assert result["taskdefinitions"] == [dict(taskDefinitionArn=_arn(2)), dict(taskDefinitionArn=_arn(1))]
    m_deregister.assert_not_called()


@pytest.mark.parametrize("check_mode", [False, True])
@patch(module_name + "._wait_for_deletion")
@patch(module_name + ".list_task_definition_arns")
def test_remove_family_nothing_to_do(m_list, m_wait, family_module, check_mode):
    family_module.check_mode = check_mode
    m_list.side_effect = _list_by_status(inactive=[_arn(1)])

    result = _run(ecs_taskdefinition.ensure_absent, MagicMock(), family_module)

    assert result["changed"] is False
    assert result["msg"] == f"No revisions of task definition family {FAMILY} to remove."
    assert result["taskdefinitions"] == []


# Waiting


@pytest.fixture(name="waiter")
def fixture_waiter():
    with patch(module_name + ".get_ecs_waiter") as m_get_waiter:
        yield m_get_waiter.return_value


@pytest.mark.parametrize(
    "wait,check_mode,arns", [(False, False, [_arn(1)]), (True, True, [_arn(1)]), (True, False, [])]
)
def test_wait_for_deletion_skipped(waiter, module, wait, check_mode, arns):
    module.params["wait"] = wait
    module.check_mode = check_mode

    ecs_taskdefinition._wait_for_deletion(MagicMock(), module, arns)

    waiter.wait.assert_not_called()


@patch(module_name + ".get_task_definition", return_value=None)
def test_wait_for_deletion_success(m_get, waiter, module):
    module.params.update(wait=True, wait_timeout=60)

    ecs_taskdefinition._wait_for_deletion(MagicMock(), module, [_arn(1), _arn(2)])

    assert waiter.wait.call_args_list[0] == call(taskDefinition=_arn(1), WaiterConfig=dict(Delay=15, MaxAttempts=5))
    assert m_get.call_count == 2


@patch(module_name + ".get_task_definition", return_value=_task_definition(1, status="DELETE_IN_PROGRESS"))
def test_wait_for_deletion_still_exists(m_get, waiter, module):
    module.params["wait"] = True

    result = _fail(ecs_taskdefinition._wait_for_deletion, MagicMock(), module, [_arn(1)])

    assert result["msg"] == f"Task definition {_arn(1)} still exists after waiting for its deletion."


@pytest.mark.parametrize(
    "reason,msg",
    [
        ("Max attempts exceeded", "Timeout waiting for task definition"),
        ("Waiter encountered a terminal failure state", "Failed waiting for task definition"),
    ],
)
def test_wait_for_deletion_waiter_error(waiter, module, reason, msg):
    module.params["wait"] = True
    waiter.wait.side_effect = botocore.exceptions.WaiterError(name="x", reason=reason, last_response={})

    result = _fail(ecs_taskdefinition._wait_for_deletion, MagicMock(), module, [_arn(1)], changed=True)

    assert result["msg"].startswith(f"{msg} {_arn(1)}")
    assert result["changed"] is True


# main


@pytest.fixture(name="main_mocks")
def fixture_main_mocks(module):
    with patch(module_name + ".AnsibleAWSModule", return_value=module), patch(
        module_name + ".ensure_present"
    ) as m_present, patch(module_name + ".ensure_absent") as m_absent:
        yield module, m_present, m_absent


@pytest.mark.parametrize("state,index", [("present", 1), ("absent", 2)])
def test_main_dispatches(main_mocks, state, index):
    main_mocks[0].params["state"] = state

    ecs_taskdefinition.main()

    main_mocks[index].assert_called_once()


def test_main_delete_requires_absent(main_mocks):
    module = main_mocks[0]
    module.params["delete"] = True

    result = _fail(ecs_taskdefinition.main)

    assert result["msg"] == "delete=true can only be used with state=absent."
    main_mocks[1].assert_not_called()


def test_main_client_error(main_mocks):
    module, m_present = main_mocks[:2]
    m_present.side_effect = botocore.exceptions.BotoCoreError()

    ecs_taskdefinition.main()

    module.fail_json_aws.assert_called_once()


def test_main_ecs_error(main_mocks):
    module, m_present = main_mocks[:2]
    m_present.side_effect = ecs_taskdefinition.AnsibleAWSError(message="boom")

    ecs_taskdefinition.main()

    module.fail_json_aws_error.assert_called_once()
