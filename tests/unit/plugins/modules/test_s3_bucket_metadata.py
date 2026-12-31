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
from ansible_collections.community.aws.plugins.modules import s3_bucket_metadata
from ansible_collections.community.aws.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
)


def make_client_error(code, message="Error"):
    return ClientError({"Error": {"Code": code, "Message": message}}, "TestOperation")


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
            "ConfigurationState": "ENABLED",
            "TableStatus": "ACTIVE",
            "TableName": "inventory",
            "TableArn": "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3/table/inventory",
        },
        "AnnotationTableConfigurationResult": {
            "ConfigurationState": "DISABLED",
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
    monkeypatch.setattr(s3_bucket_metadata.AnsibleAWSModule, "client", lambda self, service: client)
    return client


def test_create_with_three_distinct_kms_keys(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.side_effect = [
        make_client_error("NoSuchMetadataConfiguration"),
        ACTIVE_CONFIG,
    ]
    args = {
        "bucket": "my-bucket",
        "journal_days": 30,
        "journal_encryption": {
            "kms_key_arn": "arn:aws:kms:eu-central-1:111122223333:key/key-1",
        },
        "inventory_state": "ENABLED",
        "inventory_encryption": {
            "kms_key_arn": "arn:aws:kms:eu-central-1:111122223333:key/key-2",
        },
        "annotation_state": "ENABLED",
        "annotation_role": "arn:aws:iam::111122223333:role/AnnoRole",
        "annotation_encryption": {
            "kms_key_arn": "arn:aws:kms:eu-central-1:111122223333:key/key-3",
        },
        "wait": True,
    }
    with patch_module_args(args), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata.main()

    result = exc.value.args[0]
    assert result["changed"] is True
    call_cfg = mock_s3_client.create_bucket_metadata_configuration.call_args.kwargs["MetadataConfiguration"]
    assert call_cfg["JournalTableConfiguration"]["EncryptionConfiguration"]["KmsKeyArn"].endswith("key-1")
    assert call_cfg["InventoryTableConfiguration"]["EncryptionConfiguration"]["KmsKeyArn"].endswith("key-2")
    assert call_cfg["AnnotationTableConfiguration"]["EncryptionConfiguration"]["KmsKeyArn"].endswith("key-3")


def test_idempotent_no_change(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.return_value = ACTIVE_CONFIG
    args = {
        "bucket": "my-bucket",
        "journal_days": 30,
        "inventory_state": "ENABLED",
    }
    with patch_module_args(args), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata.main()

    result = exc.value.args[0]
    assert result["changed"] is False
    mock_s3_client.create_bucket_metadata_configuration.assert_not_called()
    mock_s3_client.update_bucket_metadata_journal_table_configuration.assert_not_called()
    mock_s3_client.update_bucket_metadata_inventory_table_configuration.assert_not_called()


def test_update_journal_and_inventory(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.return_value = ACTIVE_CONFIG
    args = {
        "bucket": "my-bucket",
        "journal_days": 60,
        "inventory_state": "DISABLED",
        "annotation_state": "ENABLED",
        "annotation_role": "arn:aws:iam::111122223333:role/AnnoRole",
    }
    with patch_module_args(args), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata.main()

    result = exc.value.args[0]
    assert result["changed"] is True
    mock_s3_client.update_bucket_metadata_journal_table_configuration.assert_called_once()
    mock_s3_client.update_bucket_metadata_inventory_table_configuration.assert_called_once()
    mock_s3_client.update_bucket_metadata_annotation_table_configuration.assert_called_once()


def test_delete_configuration(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.return_value = ACTIVE_CONFIG
    with patch_module_args({"bucket": "my-bucket", "state": "absent"}), pytest.raises(AnsibleExitJson) as exc:
        s3_bucket_metadata.main()

    result = exc.value.args[0]
    assert result["changed"] is True
    mock_s3_client.delete_bucket_metadata_configuration.assert_called_once_with(Bucket="my-bucket")


def test_access_denied_fails_aws(mock_s3_client):
    mock_s3_client.get_bucket_metadata_configuration.side_effect = make_client_error("AccessDenied")
    with patch_module_args({"bucket": "my-bucket"}), pytest.raises(AnsibleFailJson) as exc:
        s3_bucket_metadata.main()

    assert "AccessDenied" in exc.value.args[0]["msg"]
