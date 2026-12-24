# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.modules import ecs_taskdefinition_info

module_name = "ansible_collections.community.aws.plugins.modules.ecs_taskdefinition_info"

ARN = "arn:aws:ecs:us-east-1:123456789012:task-definition/my-family:1"


def _task_definition(revision=1):
    return dict(
        taskDefinitionArn=f"arn:aws:ecs:us-east-1:123456789012:task-definition/my-family:{revision}",
        networkMode="awsvpc",
        containerDefinitions=[
            dict(
                name="web",
                portMappings=[dict(containerPort=80)],
                dockerLabels={"com.example.myLabel": "x"},
                logConfiguration=dict(logDriver="awslogs", options={"awslogs-streamPrefix": "web"}),
            )
        ],
        volumes=[dict(name="v", dockerVolumeConfiguration=dict(driverOpts={"someOpt": "1"}, labels={"myLabel": "y"}))],
        tags={"CostCenter": "1"},
    )


def test_to_snake_keeps_user_defined_keys():
    assert ecs_taskdefinition_info.to_snake(_task_definition()) == dict(
        task_definition_arn=_task_definition()["taskDefinitionArn"],
        network_mode="awsvpc",
        container_definitions=[
            dict(
                name="web",
                port_mappings=[dict(container_port=80)],
                docker_labels={"com.example.myLabel": "x"},
                log_configuration=dict(log_driver="awslogs", options={"awslogs-streamPrefix": "web"}),
            )
        ],
        volumes=[
            dict(name="v", docker_volume_configuration=dict(driver_opts={"someOpt": "1"}, labels={"myLabel": "y"}))
        ],
        tags={"CostCenter": "1"},
    )


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.params = dict(task_definition="my-family")
    return module


@pytest.mark.parametrize("found,expected_count", [(True, 1), (False, 0)])
@patch(module_name + ".list_task_definition_arns")
@patch(module_name + ".get_task_definition")
def test_describe_by_name(m_get, m_list, module, found, expected_count):
    m_get.return_value = _task_definition() if found else None
    client = MagicMock()

    result = ecs_taskdefinition_info.describe_task_definitions(client, module)

    assert len(result) == expected_count
    m_get.assert_called_once_with(client, "my-family")
    m_list.assert_not_called()


@patch(module_name + ".list_task_definition_arns")
@patch(module_name + ".get_task_definition")
def test_describe_all_skips_vanished(m_get, m_list, module):
    module.params["task_definition"] = None
    m_list.return_value = [ARN, ARN.replace(":1", ":2")]
    m_get.side_effect = [_task_definition(1), None]
    client = MagicMock()

    result = ecs_taskdefinition_info.describe_task_definitions(client, module)

    assert [td["task_definition_arn"] for td in result] == [ARN]
    m_list.assert_called_once_with(client)


@pytest.fixture(name="main_module")
def fixture_main_module(module):
    with patch(module_name + ".AnsibleAWSModule", return_value=module):
        yield module


@patch(module_name + ".describe_task_definitions", return_value=[])
def test_main_returns_list(m_describe, main_module):
    ecs_taskdefinition_info.main()

    main_module.exit_json.assert_called_once_with(changed=False, taskdefinitions=[])


@pytest.mark.parametrize(
    "error,handler",
    [
        (botocore.exceptions.BotoCoreError(), "fail_json_aws"),
        (ecs_taskdefinition_info.AnsibleAWSError(message="boom"), "fail_json_aws_error"),
    ],
)
@patch(module_name + ".describe_task_definitions")
def test_main_errors(m_describe, main_module, error, handler):
    m_describe.side_effect = error
    main_module.fail_json_aws.side_effect = SystemExit
    main_module.fail_json_aws_error.side_effect = SystemExit

    with pytest.raises(SystemExit):
        ecs_taskdefinition_info.main()

    getattr(main_module, handler).assert_called_once()
