# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code


def get_bucket_metadata_config(module, client, bucket):
    try:
        response = client.get_bucket_metadata_configuration(Bucket=bucket)
        return response.get("MetadataConfigurationResult", {})
    except is_boto3_error_code(["NoSuchMetadataConfiguration", "NoSuchBucketMetadataConfiguration", "404"]):
        return None
    except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:  # pylint: disable=duplicate-except
        module.fail_json_aws(e, msg=f"Failed to retrieve S3 metadata configuration for bucket {bucket}")
