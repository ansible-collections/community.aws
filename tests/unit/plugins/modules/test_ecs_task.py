# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils.ecs import AnsibleEcsError
from ansible_collections.community.aws.plugins.modules import ecs_task

module_name = "ansible_collections.community.aws.plugins.modules.ecs_task"

CLUSTER = "my-cluster"
TASK = "arn:aws:ecs:eu-west-1:123456789012:task/my-cluster/0123456789abcdef"


class AnsibleExitJson(Exception):
    def __init__(self, kwargs):
        super().__init__()
        self.kwargs = kwargs


class AnsibleFailJson(AnsibleExitJson):
    pass


def _raise_exit(**kwargs):
    raise AnsibleExitJson(kwargs)


def _raise_fail(*args, **kwargs):
    raise AnsibleFailJson(kwargs)


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = dict(
        operation="run",
        cluster=CLUSTER,
        task_definition="app:1",
        overrides=None,
        count=None,
        task=None,
        container_instances=None,
        started_by=None,
        network_configuration=None,
        launch_type=None,
        tags=None,
        wait=False,
        wait_complete=False,
        wait_timeout=600,
    )
    module.exit_json.side_effect = _raise_exit
    module.fail_json.side_effect = _raise_fail
    module.fail_json_aws.side_effect = _raise_fail
    module.fail_json_aws_error.side_effect = _raise_fail
    return module


@pytest.fixture(name="client")
def fixture_client():
    client = MagicMock()
    client.run_task.return_value = {"tasks": [{"taskArn": TASK}], "failures": []}
    client.start_task.return_value = {"tasks": [{"taskArn": TASK}], "failures": []}
    client.describe_tasks.return_value = {"tasks": [_task()], "failures": []}
    return client


def _describe(client, *tasks, failures=None):
    client.describe_tasks.return_value = {"tasks": list(tasks), "failures": failures or []}


def _task(desired="RUNNING", last="RUNNING"):
    return dict(taskArn=TASK, desiredStatus=desired, lastStatus=last)


def _waiter_error(last_response=None):
    return botocore.exceptions.WaiterError(
        name="waiter", reason="Max attempts exceeded", last_response=last_response or {}
    )


def _run(func, *args):
    with pytest.raises(AnsibleExitJson) as exc:
        func(*args)
    assert not isinstance(exc.value, AnsibleFailJson), exc.value.kwargs
    return exc.value.kwargs


def _fail(func, *args):
    with pytest.raises(AnsibleFailJson) as exc:
        func(*args)
    return exc.value.kwargs


def _launch(client, module):
    return _run(ecs_task._launch_tasks, client, MagicMock(), module)


# run and start


def test_run_omits_unset_parameters(client, module):
    result = _launch(client, module)

    client.run_task.assert_called_once_with(cluster=CLUSTER, taskDefinition="app:1")
    assert result == dict(changed=True, msg="Ran 1 task(s) from app:1.", task=[{"taskArn": TASK}], failures=[])


def test_run_sends_all_parameters(client, module):
    module.params.update(
        overrides={"cpu": "256"},
        count=2,
        started_by="me",
        launch_type="FARGATE",
        network_configuration=dict(subnets=["subnet-1"], security_groups=None, assign_public_ip=None),
        tags={"Env": "test"},
    )

    _launch(client, module)

    client.run_task.assert_called_once_with(
        cluster=CLUSTER,
        taskDefinition="app:1",
        overrides={"cpu": "256"},
        count=2,
        startedBy="me",
        launchType="FARGATE",
        networkConfiguration={"awsvpcConfiguration": {"subnets": ["subnet-1"]}},
        tags=[{"key": "Env", "value": "test"}],
    )


def test_empty_network_configuration_is_ignored(client, module):
    module.params["network_configuration"] = dict(subnets=None, security_groups=None, assign_public_ip=None)

    _launch(client, module)

    assert "networkConfiguration" not in client.run_task.call_args.kwargs


def test_start_sends_container_instances(client, module):
    module.params.update(operation="start", container_instances=["ci-1"], count=3, launch_type="EC2")

    result = _launch(client, module)

    client.start_task.assert_called_once_with(cluster=CLUSTER, taskDefinition="app:1", containerInstances=["ci-1"])
    assert result["msg"] == "Started 1 task(s) from app:1."


@pytest.mark.parametrize("operation,verb", [("run", "run"), ("start", "started")])
def test_launch_check_mode(client, module, operation, verb):
    module.params["operation"] = operation
    module.check_mode = True

    result = _launch(client, module)

    msg = f"Check mode: would have {verb} task(s) from app:1."
    assert result == dict(changed=True, msg=msg, task=[], failures=[])
    client.run_task.assert_not_called()
    client.start_task.assert_not_called()


@pytest.mark.parametrize(
    "failures,reason",
    [([{"reason": "RESOURCE:MEMORY"}, {"reason": "MISSING"}], "MISSING, RESOURCE:MEMORY"), ([], "unknown")],
)
def test_nothing_launched_fails(client, module, failures, reason):
    client.run_task.return_value = {"tasks": [], "failures": failures}

    result = _fail(ecs_task._launch_tasks, client, MagicMock(), module)

    assert result["changed"] is False
    assert result["task"] == []
    assert result["failures"] == failures
    assert result["msg"] == f"No task could be launched from app:1: {reason}."


def test_partly_launched_reports_failures(client, module):
    failures = [{"reason": "AGENT"}]
    client.run_task.return_value = {"tasks": [{"taskArn": TASK}], "failures": failures}

    result = _launch(client, module)

    assert result["changed"] is True
    assert result["failures"] == failures
    assert "1 could not be placed" in result["msg"]


# Waiting


@pytest.mark.parametrize("operation", ["run", "start"])
def test_wait_uses_running_waiter(client, module, operation):
    module.params.update(operation=operation, wait=True, wait_timeout=60)

    result = _launch(client, module)

    client.get_waiter.assert_called_once_with("tasks_running")
    client.get_waiter.return_value.wait.assert_called_once_with(
        cluster=CLUSTER, tasks=[TASK], include=["TAGS"], WaiterConfig={"Delay": 6, "MaxAttempts": 11}
    )
    client.describe_tasks.assert_called_once_with(cluster=CLUSTER, tasks=[TASK], include=["TAGS"])
    assert result["task"] == [_task()]


@pytest.mark.parametrize("wait", [False, True])
def test_wait_complete_returns_stopped_tasks(client, module, wait):
    module.params.update(wait=wait, wait_complete=True)
    _describe(client, _task("STOPPED", "STOPPED"))

    result = _launch(client, module)

    client.get_waiter.assert_called_once_with("tasks_stopped")
    assert result["task"] == [_task("STOPPED", "STOPPED")]


@pytest.mark.parametrize("option,state", [("wait", "run"), ("wait_complete", "stop")])
def test_launch_waiter_error(client, module, option, state):
    module.params[option] = True
    client.get_waiter.return_value.wait.side_effect = _waiter_error()

    result = _fail(ecs_task._launch_tasks, client, MagicMock(), module)

    assert result["msg"] == f"Failed waiting for the task(s) to {state}"
    assert result["changed"] is True
    assert result["task"] == [{"taskArn": TASK}]


@pytest.mark.parametrize("option", ["wait", "wait_complete"])
def test_partly_launched_waiter_error_keeps_failures(client, module, option):
    failures = [{"reason": "RESOURCE:MEMORY"}]
    client.run_task.return_value = {"tasks": [{"taskArn": TASK}], "failures": failures}
    client.get_waiter.return_value.wait.side_effect = _waiter_error()
    module.params[option] = True

    result = _fail(ecs_task._launch_tasks, client, MagicMock(), module)

    assert result["failures"] == failures


# stop


@pytest.fixture(name="stop_module")
def fixture_stop_module(module):
    module.params.update(operation="stop", task=TASK)
    return module


@pytest.mark.parametrize("check_mode", [False, True])
@pytest.mark.parametrize("failures", [[], [{"arn": TASK, "reason": "MISSING"}]])
def test_stop_missing_task(client, stop_module, check_mode, failures):
    stop_module.check_mode = check_mode
    _describe(client, failures=failures)

    result = _run(ecs_task._stop_task, client, stop_module)

    assert result == dict(changed=False, msg=f"Task {TASK} does not exist.", task={})
    client.stop_task.assert_not_called()


def test_stop_unknown_describe_failure(client, stop_module):
    _describe(client, failures=[{"arn": TASK, "reason": "OTHER"}])

    result = _fail(ecs_task._stop_task, client, stop_module)

    assert result["task"] == {}
    client.stop_task.assert_not_called()


def test_stop_check_mode_returns_the_task(client, stop_module):
    stop_module.check_mode = True
    stop_module.params["wait"] = True
    _describe(client, _task())

    result = _run(ecs_task._stop_task, client, stop_module)

    assert result == dict(changed=True, msg=f"Check mode: would have stopped task {TASK}.", task=_task())
    client.stop_task.assert_not_called()
    client.get_waiter.assert_not_called()


@pytest.mark.parametrize("wait", [False, True])
def test_stop_running_task(client, stop_module, wait):
    stop_module.params["wait"] = wait
    stopped = _task("STOPPED", "STOPPED")
    client.describe_tasks.side_effect = [{"tasks": [_task()]}, {"tasks": [stopped]}]
    client.stop_task.return_value = {"task": _task("STOPPED")}

    result = _run(ecs_task._stop_task, client, stop_module)

    expected = stopped if wait else _task("STOPPED")
    assert result == dict(changed=True, msg=f"Stopped task {TASK}.", task=expected)
    assert client.get_waiter.called is wait


@pytest.mark.parametrize("check_mode,wait,last", [(False, False, "STOPPING"), (True, True, "STOPPING")])
def test_stop_stopping_task_without_waiting(client, stop_module, check_mode, wait, last):
    stop_module.check_mode = check_mode
    stop_module.params["wait"] = wait
    _describe(client, _task("STOPPED", last))

    result = _run(ecs_task._stop_task, client, stop_module)

    assert result["changed"] is False
    client.stop_task.assert_not_called()
    client.get_waiter.assert_not_called()


@pytest.mark.parametrize("last,waits", [("STOPPING", True), ("STOPPED", False)])
def test_stop_already_stopped_with_wait(client, stop_module, last, waits):
    stop_module.params["wait"] = True
    stopped = _task("STOPPED", "STOPPED")
    first = _task("STOPPED", last)
    client.describe_tasks.side_effect = [{"tasks": [first]}, {"tasks": [stopped]}]

    result = _run(ecs_task._stop_task, client, stop_module)

    assert result == dict(changed=False, msg=f"Task {TASK} is already stopped or stopping.", task=stopped)
    assert client.get_waiter.called is waits


def test_stop_already_stopping_waiter_error(client, stop_module):
    stop_module.params["wait"] = True
    _describe(client, _task("STOPPED", "STOPPING"))
    client.get_waiter.return_value.wait.side_effect = _waiter_error()

    result = _fail(ecs_task._stop_task, client, stop_module)

    assert result["changed"] is False
    assert result["task"] == _task("STOPPED", "STOPPING")


@pytest.mark.parametrize("operation,state", [("run", "run"), ("stop", "stop")])
def test_waiter_error_returns_the_current_tasks(client, module, operation, state):
    module.params.update(operation=operation, task=TASK, wait=True)
    current = dict(_task("STOPPED", "STOPPED"), stoppedReason="CannotPullContainerError")
    client.get_waiter.return_value.wait.side_effect = _waiter_error({"tasks": [current]})
    client.stop_task.return_value = {"task": _task("STOPPED")}
    args = (client, module) if operation == "stop" else (client, MagicMock(), module)
    func = ecs_task._stop_task if operation == "stop" else ecs_task._launch_tasks

    result = _fail(func, *args)

    assert result["msg"] == f"Failed waiting for the task(s) to {state} (CannotPullContainerError)"
    assert result["task"] == (current if operation == "stop" else [current])


def test_stop_waiter_error(client, stop_module):
    stop_module.params["wait"] = True
    _describe(client, _task())
    client.stop_task.return_value = {"task": _task("STOPPED")}
    client.get_waiter.return_value.wait.side_effect = _waiter_error()

    result = _fail(ecs_task._stop_task, client, stop_module)

    assert result["msg"] == "Failed waiting for the task(s) to stop"
    assert result["changed"] is True
    assert "failures" not in result


# main


@pytest.mark.parametrize("operation,handler", [("run", "_launch_tasks"), ("stop", "_stop_task")])
def test_main_dispatch(module, operation, handler):
    module.params.update(operation=operation, wait_complete=True)

    with patch(f"{module_name}.AnsibleAWSModule", return_value=module), patch(f"{module_name}.{handler}") as func:
        ecs_task.main()

    func.assert_called_once()
    assert module.warn.called is (operation == "stop")


@pytest.mark.parametrize(
    "error,method",
    [
        (AnsibleEcsError(message="boom"), "fail_json_aws_error"),
        (botocore.exceptions.NoRegionError(), "fail_json_aws"),
    ],
)
def test_main_errors(module, error, method):
    module.client.side_effect = error

    with patch(f"{module_name}.AnsibleAWSModule", return_value=module):
        _fail(ecs_task.main)

    getattr(module, method).assert_called_once()
