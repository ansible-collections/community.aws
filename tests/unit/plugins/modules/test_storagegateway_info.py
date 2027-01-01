# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import Mock
from unittest.mock import call

import boto3
import pytest

from ansible_collections.community.aws.plugins.modules.storagegateway_info import SGWInformationManager


def test_each_tape_belongs_only_to_its_gateway(monkeypatch):
    client = boto3.client(
        "storagegateway", region_name="us-east-1", aws_access_key_id="test", aws_secret_access_key="test"
    )
    module = Mock(params={"gather_tapes": True})
    manager = SGWInformationManager(client, module)
    prefix = "arn:aws:storagegateway:us-east-1:123456789012:gateway/sgw-"
    first, second, empty, file_share = (prefix + suffix for suffix in ("00000001", "00000002", "00000003", "00000004"))
    manager.list_gateways = Mock(
        return_value=[
            {"gateway_type": "VTL", "gateway_arn": first},
            {"gateway_type": "VTL", "gateway_arn": second},
            {"gateway_type": "VTL", "gateway_arn": empty},
            {"gateway_type": "FILE_S3", "gateway_arn": file_share},
        ]
    )
    pages = {
        None: {
            "TapeInfos": [
                {"GatewayARN": second, "TapeBarcode": "TAPE2"},
                {"TapeBarcode": "SHELF", "TapeStatus": "ARCHIVED"},
            ],
            "Marker": "next",
        },
        "next": {"TapeInfos": [{"GatewayARN": first, "TapeBarcode": "TAPE1"}]},
    }
    monkeypatch.setattr(client, "list_tapes", Mock(side_effect=lambda **kwargs: pages[kwargs.get("Marker")]))

    manager.fetch()

    module.exit_json.assert_called_once_with(
        gateways=[
            {"gateway_type": "VTL", "gateway_arn": first, "tapes": [{"tape_barcode": "TAPE1"}]},
            {"gateway_type": "VTL", "gateway_arn": second, "tapes": [{"tape_barcode": "TAPE2"}]},
            {"gateway_type": "VTL", "gateway_arn": empty, "tapes": []},
            {"gateway_type": "FILE_S3", "gateway_arn": file_share},
        ]
    )
    assert client.list_tapes.call_args_list == [call(Limit=100), call(Marker="next", Limit=100)]


@pytest.mark.parametrize(("gather_tapes", "gateway_type"), [(False, "VTL"), (True, "FILE_S3")])
def test_does_not_list_tapes_unless_needed(gather_tapes, gateway_type):
    client = Mock()
    module = Mock(params={"gather_tapes": gather_tapes})
    manager = SGWInformationManager(client, module)
    gateways = [{"gateway_type": gateway_type, "gateway_arn": "example-gateway"}]
    manager.list_gateways = Mock(return_value=gateways)

    manager.fetch()

    client.list_tapes.assert_not_called()
    client.get_paginator.assert_not_called()
    assert "tapes" not in gateways[0]
