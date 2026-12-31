# (c) 2026 Red Hat Inc.
# GNU General Public License v3.0+ (see COPYING or https://gnu.org)

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

try:
    from botocore.exceptions import ClientError
except ImportError:
    pytestmark = pytest.mark.skip("botocore is required for this test")

from ansible.module_utils.testing import patch_module_args
from ansible_collections.community.aws.plugins.modules import s3_bucket_metadata_info
from ansible_collections.community.aws.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
)


def make_client_error(code, message="Error"):
    return ClientError({"Error": {"Code": code, "Message": message}}, "GetBucketMetadataConfiguration")


ACTIVE_CONFIG = {
    "MetadataConfigurationResult": {
        "DestinationResult": {
            "TableBucketType": "aws",
            "TableBucketArn": "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3",
            "TableNamespace": "b_my-bucket",
        },
        "JournalTableConfigurationResult": {
            "TableStatus": "ACTIVE",
            "TableName": "journal",
            "TableArn": "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3/table/journal",
            "RecordExpiration": {"Expiration": "ENABLED", "Days": 30},
        },
        "InventoryTableConfigurationResult": {
            "TableStatus": "ACTIVE",
            "TableName": "inventory",
            "TableArn": "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3/table/inventory",
        },
    }
}


@pytest.fixture(autouse=True)
def patch_module_exit(monkeypatch):
    monkeypatch.setattr("ansible.module_utils.basic.AnsibleModule.exit_json", exit_json)
    monkeypatch.setattr("ansible.module_utils.basic.AnsibleModule.fail_json", fail_json)


@pytest.fixture
def mock_s3_client(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(s3_bucket_metadata_info.AnsibleAWSModule, "client", lambda self, service: client)
    return client


def test_get_existing_configuration(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.return_value = ACTIVE_CONFIG
    with patch_module_args({"bucket": "my-bucket"}), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata_info.main()

    result = exc.value.args[0]
    assert result["changed"] is False
    assert result["configuration"]["destination_result"]["table_namespace"] == "b_my-bucket"
    assert result["configuration"]["journal_table_configuration_result"]["table_status"] == "ACTIVE"


def test_get_missing_configuration_returns_empty_dict(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.side_effect = make_client_error("NoSuchMetadataConfiguration")
    with patch_module_args({"bucket": "my-bucket"}), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata_info.main()

    result = exc.value.args[0]
    assert result["changed"] is False
    assert result["configuration"] == {}


def test_get_access_denied_fails_aws(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.side_effect = make_client_error("AccessDenied")
    with patch_module_args({"bucket": "my-bucket"}), pytest.raises(AnsibleFailJson) as exc:
        s3_bucket_metadata_info.main()

    assert "AccessDenied" in exc.value.args[0]["msg"]
