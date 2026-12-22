# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from collections import defaultdict
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

from ansible_collections.community.aws.plugins.modules import elb_target_group

TG_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/test/0123456789abcdef"


def _update(current, **options):
    """Run the module code against an existing TCP target group and return the ModifyTargetGroup arguments."""
    module = MagicMock()
    module.params = defaultdict(lambda: None)
    module.params.update(
        name="test", target_type="instance", protocol="tcp", port=80, vpc_id="vpc-1", purge_tags=True, **options
    )
    target_group = {
        "TargetGroupArn": TG_ARN,
        "TargetGroupName": "test",
        "Protocol": "TCP",
        "Port": 80,
        "VpcId": "vpc-1",
        "HealthCheckPort": "traffic-port",
        **current,
    }
    connection = MagicMock()
    connection.describe_tags.return_value = {"TagDescriptions": [{"Tags": []}]}
    connection.describe_target_group_attributes.return_value = {"Attributes": []}
    with patch.object(elb_target_group, "get_target_group", side_effect=lambda *args: dict(target_group)):
        elb_target_group.create_or_update_target_group(connection, module)

    changed = module.exit_json.call_args.kwargs["changed"]
    assert changed == connection.modify_target_group.called
    if not changed:
        return None
    request = dict(connection.modify_target_group.call_args.kwargs)
    assert request.pop("TargetGroupArn") == TG_ARN
    request.pop("aws_retry")
    return request


TCP_CHECK = {"HealthCheckProtocol": "TCP"}
HTTPS_CHECK = {"HealthCheckProtocol": "HTTPS", "HealthCheckPath": "/", "Matcher": {"HttpCode": "200-399,401"}}


@pytest.mark.parametrize(
    "current, options, expected",
    [
        pytest.param(
            TCP_CHECK,
            dict(health_check_protocol="https", health_check_path="/", successful_response_codes="200-399,401"),
            HTTPS_CHECK,
            id="tcp_to_https",
        ),
        pytest.param(
            HTTPS_CHECK,
            dict(health_check_protocol="tcp"),
            {"HealthCheckProtocol": "TCP"},
            id="https_to_tcp",
        ),
        pytest.param(
            HTTPS_CHECK,
            dict(health_check_protocol="https", health_check_path="/", successful_response_codes="401,200-399"),
            None,
            id="https_unchanged",
        ),
        pytest.param(
            HTTPS_CHECK,
            dict(health_check_protocol="https", health_check_path="/ready", successful_response_codes="200"),
            {"HealthCheckPath": "/ready", "Matcher": {"HttpCode": "200"}},
            id="https_new_path_and_codes",
        ),
    ],
)
def test_update_health_check(current, options, expected):
    assert _update(current, **options) == expected
