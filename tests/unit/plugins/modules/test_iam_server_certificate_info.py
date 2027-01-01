# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from datetime import datetime

import boto3
import pytest
from botocore.stub import Stubber

# isort: split
from ansible_collections.community.aws.plugins.modules.iam_server_certificate_info import get_server_certs


@pytest.fixture
def iam():
    return boto3.client("iam", region_name="us-east-1", aws_access_key_id="testing", aws_secret_access_key="testing")


def metadata(name):
    return {
        "Path": "/",
        "ServerCertificateName": name,
        "ServerCertificateId": f"ASCAEXAMPLE0000{name.upper()}",
        "Arn": f"arn:aws:iam::123456789012:server-certificate/{name}",
        "UploadDate": datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
        "Expiration": datetime.fromisoformat("2027-01-01T00:00:00+00:00"),
    }


def stub_get(stub, cert):
    name = cert["ServerCertificateName"]
    stub.add_response(
        "get_server_certificate",
        {"ServerCertificate": {"ServerCertificateMetadata": cert, "CertificateBody": f"body for {name}"}},
        {"ServerCertificateName": name},
    )


def test_lists_certificates_from_all_pages(iam):
    first, second = metadata("first"), metadata("second")
    with Stubber(iam) as stub:
        stub.add_response(
            "list_server_certificates",
            {"ServerCertificateMetadataList": [first], "IsTruncated": True, "Marker": "next-page"},
            {},
        )
        stub_get(stub, first)
        stub.add_response(
            "list_server_certificates",
            {"ServerCertificateMetadataList": [second], "IsTruncated": False},
            {"Marker": "next-page"},
        )
        stub_get(stub, second)
        certs = get_server_certs(iam)
        assert set(certs) == {"first", "second"}
        assert certs["second"]["certificate_body"] == "body for second"
        stub.assert_no_pending_responses()


def test_named_lookup_does_not_list_certificates(iam):
    with Stubber(iam) as stub:
        stub_get(stub, metadata("example"))
        certs = get_server_certs(iam, "example")
        assert list(certs) == ["example"]
        assert certs["example"]["certificate_body"] == "body for example"
        stub.assert_no_pending_responses()


def test_empty_certificate_list(iam):
    with Stubber(iam) as stub:
        stub.add_response("list_server_certificates", {"ServerCertificateMetadataList": [], "IsTruncated": False}, {})
        assert get_server_certs(iam) == {}
        stub.assert_no_pending_responses()
