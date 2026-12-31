#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type


DOCUMENTATION = r"""
---
module: s3_bucket_metadata_info
version_added: 12.2.0
short_description: Retrieve AWS S3 Metadata V2 table configuration details
description:
  - Retrieve the AWS S3 Metadata V2 configuration (Journal, Live Inventory, and Annotation tables) for a general-purpose S3 bucket.
options:
  bucket:
    description:
      - Name of the general-purpose S3 bucket to inspect.
    type: str
    required: true
author:
  - Ansible Community (@ansible)
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
- name: Retrieve S3 Metadata V2 configuration for a bucket
  community.aws.s3_bucket_metadata_info:
    bucket: my-source-bucket
    region: eu-central-1
  register: metadata_info

- name: Display S3 Tables destination namespace
  ansible.builtin.debug:
    var: metadata_info.configuration.destination_result.table_namespace
"""

RETURN = r"""
configuration:
  description:
    - The metadata configuration details returned by AWS S3.
    - Returns an empty dictionary when no metadata configuration exists on the bucket.
  returned: always
  type: dict
  sample:
    destination_result:
      table_bucket_type: aws
      table_bucket_arn: "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3"
      table_namespace: "b_my-source-bucket"
    journal_table_configuration_result:
      table_status: ACTIVE
      table_name: journal
      table_arn: "arn:aws:s3tables:eu-central-1:111122223333:bucket/aws-s3/table/..."
      record_expiration:
        expiration: ENABLED
        days: 30
    inventory_table_configuration_result:
      configuration_state: ENABLED
      table_status: ACTIVE
      table_name: inventory
    annotation_table_configuration_result:
      configuration_state: DISABLED
"""

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict

from ansible_collections.amazon.aws.plugins.module_utils.modules import AnsibleAWSModule
from ansible_collections.community.aws.plugins.module_utils.s3_metadata import get_bucket_metadata_config


def main():
    argument_spec = dict(
        bucket=dict(type="str", required=True),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    client = module.client("s3")
    bucket = module.params["bucket"]

    result = get_bucket_metadata_config(module, client, bucket) or {}

    module.exit_json(changed=False, configuration=camel_dict_to_snake_dict(result))


if __name__ == "__main__":
    main()
