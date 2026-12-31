#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type


DOCUMENTATION = r"""
---
module: s3_bucket_metadata
version_added: 12.2.0
short_description: Manage AWS S3 Metadata V2 table configurations
description:
  - Create, update, or delete AWS S3 Metadata V2 configurations on general-purpose buckets.
  - Supports Journal, Live Inventory, and Annotation Apache Iceberg tables managed by S3 Tables.
  - Polls table creation and updates until all configured tables reach C(ACTIVE) status.
  - S3 Metadata table encryption settings are immutable after creation; changing encryption
    requires deleting (I(state=absent)) and recreating the configuration.
options:
  bucket:
    description:
      - Name of the general-purpose S3 bucket to configure.
    type: str
    required: true
  state:
    description:
      - Whether the metadata configuration should be present or absent.
    type: str
    default: present
    choices: [present, absent]
  journal_expiration:
    description:
      - Whether record expiration is enabled on the mandatory journal table.
    type: str
    default: ENABLED
    choices: [ENABLED, DISABLED]
  journal_days:
    description:
      - Retention period in days for journal records when I(journal_expiration=ENABLED).
      - Must be at least 7 days.
    type: int
    default: 30
  journal_encryption:
    description:
      - Server-side encryption configuration applied when creating the journal table.
    type: dict
    suboptions:
      sse_algorithm:
        description:
          - Server-side encryption algorithm to use.
          - Defaults to C(aws:kms) when O(journal_encryption.kms_key_arn) is specified, otherwise C(AES256).
        type: str
        choices: ['AES256', 'aws:kms']
      kms_key_arn:
        description:
          - ARN of the AWS KMS key to use.
          - Required when O(journal_encryption.sse_algorithm=aws:kms).
          - When specified without O(journal_encryption.sse_algorithm), C(aws:kms) is inferred automatically.
        type: str
  inventory_state:
    description:
      - State of the live inventory metadata table.
    type: str
    default: ENABLED
    choices: [ENABLED, DISABLED]
  inventory_encryption:
    description:
      - Server-side encryption configuration applied when creating or enabling the inventory table.
    type: dict
    suboptions:
      sse_algorithm:
        description:
          - Server-side encryption algorithm to use.
          - Defaults to C(aws:kms) when O(inventory_encryption.kms_key_arn) is specified, otherwise C(AES256).
        type: str
        choices: ['AES256', 'aws:kms']
      kms_key_arn:
        description:
          - ARN of the AWS KMS key to use.
          - Required when O(inventory_encryption.sse_algorithm=aws:kms).
          - When specified without O(inventory_encryption.sse_algorithm), C(aws:kms) is inferred automatically.
        type: str
  annotation_state:
    description:
      - State of the object annotation metadata table.
    type: str
    default: DISABLED
    choices: [ENABLED, DISABLED]
  annotation_role:
    description:
      - ARN of the IAM role assumed by C(metadata.s3.amazonaws.com) to read object annotations.
      - Required when I(annotation_state=ENABLED).
    type: str
  annotation_encryption:
    description:
      - Server-side encryption configuration applied when creating or enabling the annotation table.
    type: dict
    suboptions:
      sse_algorithm:
        description:
          - Server-side encryption algorithm to use.
          - Defaults to C(aws:kms) when O(annotation_encryption.kms_key_arn) is specified, otherwise C(AES256).
        type: str
        choices: ['AES256', 'aws:kms']
      kms_key_arn:
        description:
          - ARN of the AWS KMS key to use.
          - Required when O(annotation_encryption.sse_algorithm=aws:kms).
          - When specified without O(annotation_encryption.sse_algorithm), C(aws:kms) is inferred automatically.
        type: str
  wait:
    description:
      - Wait for all configured metadata tables to reach C(ACTIVE) status before returning.
    type: bool
    default: true
  wait_timeout:
    description:
      - Maximum time in seconds to wait for metadata tables to become C(ACTIVE).
    type: int
    default: 600
  wait_interval:
    description:
      - Polling interval in seconds when I(wait=true).
    type: int
    default: 10
author:
  - Ansible Community (@ansible)
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
- name: Enable journal, live inventory, and annotation metadata tables
  community.aws.s3_bucket_metadata:
    bucket: my-source-bucket
    region: eu-central-1
    journal_expiration: ENABLED
    journal_days: 30
    inventory_state: ENABLED
    annotation_state: ENABLED
    annotation_role: "arn:aws:iam::111122223333:role/S3MetadataAnnotationRole"
    wait: true

- name: Configure S3 Metadata tables with KMS encryption on creation
  community.aws.s3_bucket_metadata:
    bucket: my-source-bucket
    region: eu-central-1
    journal_days: 90
    journal_encryption:
      sse_algorithm: "aws:kms"
      kms_key_arn: "arn:aws:kms:eu-central-1:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab"
    inventory_state: ENABLED
    inventory_encryption:
      sse_algorithm: "aws:kms"
      kms_key_arn: "arn:aws:kms:eu-central-1:111122223333:key/2234abcd-12ab-34cd-56ef-1234567890ab"
    annotation_state: ENABLED
    annotation_role: "arn:aws:iam::111122223333:role/S3MetadataAnnotationRole"
    annotation_encryption:
      sse_algorithm: "aws:kms"
      kms_key_arn: "arn:aws:kms:eu-central-1:111122223333:key/3234abcd-12ab-34cd-56ef-1234567890ab"

- name: Remove S3 Metadata configuration from a bucket
  community.aws.s3_bucket_metadata:
    bucket: my-source-bucket
    state: absent
"""

RETURN = r"""
configuration:
  description: The metadata configuration details returned by AWS S3.
  returned: when I(state=present)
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

import copy
import time

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict

from ansible_collections.amazon.aws.plugins.module_utils.modules import AnsibleAWSModule
from ansible_collections.community.aws.plugins.module_utils.s3_metadata import get_bucket_metadata_config


def build_encryption_config(module, enc_param):
    if not enc_param:
        return None
    kms_key_arn = enc_param.get("kms_key_arn")
    sse_algorithm = enc_param.get("sse_algorithm")

    if sse_algorithm == "AES256" and kms_key_arn:
        module.fail_json(msg="kms_key_arn cannot be specified when sse_algorithm is 'AES256'.")

    if not sse_algorithm:
        sse_algorithm = "aws:kms" if kms_key_arn else "AES256"

    cfg = {"SseAlgorithm": sse_algorithm}
    if kms_key_arn:
        cfg["KmsKeyArn"] = kms_key_arn
    return cfg


def wait_for_active_tables(module, client, bucket, timeout, interval):
    deadline = time.time() + timeout
    while time.time() < deadline:
        cfg = get_bucket_metadata_config(module, client, bucket) or {}
        statuses = []
        for key in (
            "JournalTableConfigurationResult",
            "InventoryTableConfigurationResult",
            "AnnotationTableConfigurationResult",
        ):
            block = cfg.get(key, {})
            if block.get("Error"):
                module.fail_json(msg=f"S3 metadata table error in {key}: {block['Error']}")
            if block.get("TableStatus"):
                statuses.append(block["TableStatus"])
        if statuses and all(status == "ACTIVE" for status in statuses):
            return cfg
        time.sleep(interval)

    module.fail_json(msg=f"Timed out after {timeout}s waiting for S3 metadata tables on {bucket} to become ACTIVE")


def main():
    encryption_spec = dict(
        type="dict",
        options=dict(
            sse_algorithm=dict(type="str", required=False, choices=["AES256", "aws:kms"]),
            kms_key_arn=dict(type="str", required=False, no_log=False),
        ),
        required_one_of=[
            ("sse_algorithm", "kms_key_arn"),
        ],
        required_if=[
            ("sse_algorithm", "aws:kms", ["kms_key_arn"]),
        ],
    )
    argument_spec = dict(
        bucket=dict(type="str", required=True),
        state=dict(type="str", default="present", choices=["present", "absent"]),
        journal_expiration=dict(type="str", default="ENABLED", choices=["ENABLED", "DISABLED"]),
        journal_days=dict(type="int", default=30),
        journal_encryption=copy.deepcopy(encryption_spec),
        inventory_state=dict(type="str", default="ENABLED", choices=["ENABLED", "DISABLED"]),
        inventory_encryption=copy.deepcopy(encryption_spec),
        annotation_state=dict(type="str", default="DISABLED", choices=["ENABLED", "DISABLED"]),
        annotation_role=dict(type="str", required=False),
        annotation_encryption=copy.deepcopy(encryption_spec),
        wait=dict(type="bool", default=True),
        wait_timeout=dict(type="int", default=600),
        wait_interval=dict(type="int", default=10),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        required_if=[("annotation_state", "ENABLED", ("annotation_role",))],
        supports_check_mode=True,
    )

    client = module.client("s3")
    bucket = module.params["bucket"]
    state = module.params["state"]

    current = get_bucket_metadata_config(module, client, bucket)

    if state == "absent":
        if not current:
            module.exit_json(changed=False)
        if not module.check_mode:
            try:
                client.delete_bucket_metadata_configuration(Bucket=bucket)
            except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
                module.fail_json_aws(e, msg=f"Failed to delete S3 metadata configuration for bucket {bucket}")
        module.exit_json(changed=True)

    journal_expiration = module.params["journal_expiration"]
    journal_days = module.params["journal_days"]
    journal_cfg = {"RecordExpiration": {"Expiration": journal_expiration}}
    if journal_expiration == "ENABLED":
        journal_cfg["RecordExpiration"]["Days"] = journal_days
    journal_enc = build_encryption_config(module, module.params["journal_encryption"])
    if journal_enc:
        journal_cfg["EncryptionConfiguration"] = journal_enc

    inventory_state = module.params["inventory_state"]
    inventory_cfg = {"ConfigurationState": inventory_state}
    inventory_enc = build_encryption_config(module, module.params["inventory_encryption"])
    if inventory_enc:
        inventory_cfg["EncryptionConfiguration"] = inventory_enc

    annotation_state = module.params["annotation_state"]
    annotation_role = module.params["annotation_role"]
    annotation_cfg = {"ConfigurationState": annotation_state}
    if annotation_role:
        annotation_cfg["Role"] = annotation_role
    annotation_enc = build_encryption_config(module, module.params["annotation_encryption"])
    if annotation_enc:
        annotation_cfg["EncryptionConfiguration"] = annotation_enc

    if not current:
        if not module.check_mode:
            try:
                client.create_bucket_metadata_configuration(
                    Bucket=bucket,
                    MetadataConfiguration={
                        "JournalTableConfiguration": journal_cfg,
                        "InventoryTableConfiguration": inventory_cfg,
                        "AnnotationTableConfiguration": annotation_cfg,
                    },
                )
            except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
                module.fail_json_aws(e, msg=f"Failed to create S3 metadata configuration for bucket {bucket}")

            if module.params["wait"]:
                current = wait_for_active_tables(
                    module, client, bucket, module.params["wait_timeout"], module.params["wait_interval"]
                )
            else:
                current = get_bucket_metadata_config(module, client, bucket) or {}

        module.exit_json(changed=True, configuration=camel_dict_to_snake_dict(current or {}))

    changed = False

    curr_journal_exp = current.get("JournalTableConfigurationResult", {}).get("RecordExpiration", {})
    if curr_journal_exp.get("Expiration") != journal_expiration or (
        journal_expiration == "ENABLED" and curr_journal_exp.get("Days") != journal_days
    ):
        changed = True
        if not module.check_mode:
            try:
                client.update_bucket_metadata_journal_table_configuration(
                    Bucket=bucket, JournalTableConfiguration=journal_cfg
                )
            except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
                module.fail_json_aws(e, msg=f"Failed to update journal table configuration for bucket {bucket}")

    curr_inventory = current.get("InventoryTableConfigurationResult", {})
    if curr_inventory.get("ConfigurationState") != inventory_state:
        changed = True
        if not module.check_mode:
            try:
                client.update_bucket_metadata_inventory_table_configuration(
                    Bucket=bucket, InventoryTableConfiguration=inventory_cfg
                )
            except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
                module.fail_json_aws(e, msg=f"Failed to update inventory table configuration for bucket {bucket}")

    curr_annotation = current.get("AnnotationTableConfigurationResult", {})
    if curr_annotation.get("ConfigurationState") != annotation_state or (
        annotation_role and curr_annotation.get("Role") != annotation_role
    ):
        changed = True
        if not module.check_mode:
            try:
                client.update_bucket_metadata_annotation_table_configuration(
                    Bucket=bucket, AnnotationTableConfiguration=annotation_cfg
                )
            except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
                module.fail_json_aws(e, msg=f"Failed to update annotation table configuration for bucket {bucket}")

    if not module.check_mode:
        if module.params["wait"]:
            current = wait_for_active_tables(
                module, client, bucket, module.params["wait_timeout"], module.params["wait_interval"]
            )
        elif changed:
            current = get_bucket_metadata_config(module, client, bucket) or {}

    module.exit_json(changed=changed, configuration=camel_dict_to_snake_dict(current or {}))


if __name__ == "__main__":
    main()
