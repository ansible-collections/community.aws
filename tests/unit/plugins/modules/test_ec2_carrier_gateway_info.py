# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

import boto3
import pytest
from botocore.stub import Stubber

from ansible_collections.amazon.aws.plugins.module_utils.retries import RetryingBotoClientWrapper

from ansible_collections.community.aws.plugins.modules import ec2_carrier_gateway_info


@pytest.mark.parametrize(
    "pages",
    [
        pytest.param([[]], id="no-matches"),
        pytest.param([["cagw-1"]], id="single-page"),
        pytest.param([["cagw-1"], ["cagw-2"]], id="two-pages"),
        pytest.param([[], ["cagw-2"]], id="empty-page-with-token"),
    ],
)
def test_list_carrier_gateways(mocker, pages):
    client = boto3.client("ec2", region_name="us-east-1", aws_access_key_id="testing", aws_secret_access_key="testing")
    module = mocker.patch.object(ec2_carrier_gateway_info, "AnsibleAWSModule").return_value
    module.params = {"filters": {"state": "available"}, "carrier_gateway_ids": None}
    module.client.return_value = RetryingBotoClientWrapper(client, lambda method: method)

    with Stubber(client) as stubber:
        for i, ids in enumerate(pages):
            params = {"Filters": [{"Name": "state", "Values": ["available"]}]}
            if i:
                params["NextToken"] = str(i)
            response = {"CarrierGateways": [{"CarrierGatewayId": gw, "VpcId": "vpc-1", "Tags": []} for gw in ids]}
            if i < len(pages) - 1:
                response["NextToken"] = str(i + 1)
            stubber.add_response("describe_carrier_gateways", response, params)

        ec2_carrier_gateway_info.main()

        expected = [{"carrier_gateway_id": gw, "vpc_id": "vpc-1", "tags": {}} for ids in pages for gw in ids]
        module.exit_json.assert_called_once_with(carrier_gateways=expected)
        stubber.assert_no_pending_responses()
