#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ses_receipt_rule
version_added: 13.0.0
short_description: Manages the rules of an SES receipt rule set
description:
  - Create, update or delete one rule in an existing SES receipt rule set.
  - Create the rule set itself with M(community.aws.ses_rule_set).

author:
  - Nicolas Boutet (@boutetnico)

options:
  actions:
    description:
      - Actions run on matching mail, in order.
      - Each item has one key, the action type, whose value holds the action parameters
        in snake case, for example an V(sns) key holding C(topic_arn) and C(encoding).
      - Valid action types are V(add_header), V(bounce), V(lambda), V(s3), V(sns), V(stop) and V(workmail).
      - Required when O(state=present).
    elements: dict
    type: list
  after:
    description:
      - Name of the rule after which a new rule is inserted.
      - Without it, SES inserts the new rule at the beginning of the rule set, so rules created
        one after the other end up in reverse order.
      - Only used when the rule is created. The position of an existing rule is neither checked nor changed.
    type: str
  enabled:
    description:
      - Whether the rule is active.
    default: true
    type: bool
  name:
    description:
      - Name of the rule.
    required: true
    type: str
  recipients:
    description:
      - Addresses or domains the rule applies to. An empty list matches every verified domain.
    default: []
    elements: str
    type: list
  rule_set:
    description:
      - Name of the receipt rule set.
    required: true
    type: str
  scan_enabled:
    description:
      - Whether SES scans incoming mail for spam and viruses.
    default: true
    type: bool
  state:
    description:
      - Whether the rule exists.
    choices: [present, absent]
    default: present
    type: str
  tls_policy:
    description:
      - Whether SES requires TLS on incoming mail.
    choices: [Optional, Require]
    default: Optional
    type: str

extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Ensure unsubscribe mail is published to SNS
  community.aws.ses_receipt_rule:
    actions:
      - sns:
          encoding: UTF-8
          topic_arn: arn:aws:sns:eu-west-1:123456789012:unsubscribes
    name: unsubscribe
    recipients:
      - unsubscribe@unsub.example.com
    rule_set: default-rule-set
"""

RETURN = r"""
rule:
  description: The rule, as returned by DescribeReceiptRule with snake case keys.
  returned: when O(state=present), except in check mode when the rule changes
  type: dict
  sample: {
    "actions": [{"sns_action": {"encoding": "UTF-8", "topic_arn": "arn:aws:sns:eu-west-1:123456789012:unsubscribes"}}],
    "enabled": true,
    "name": "unsubscribe",
    "recipients": ["unsubscribe@unsub.example.com"],
    "scan_enabled": true,
    "tls_policy": "Optional"
  }
"""

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict

from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry

from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
except ImportError:
    pass  # Handled by AnsibleAWSModule

ACTION_TYPES = {
    "add_header": "AddHeaderAction",
    "bounce": "BounceAction",
    "lambda": "LambdaAction",
    "s3": "S3Action",
    "sns": "SNSAction",
    "stop": "StopAction",
    "workmail": "WorkmailAction",
}

# Defaults applied by SES, set on both sides of the comparison so that omitting them is idempotent.
ACTION_DEFAULTS = {
    "LambdaAction": {"InvocationType": "Event"},
    "SNSAction": {"Encoding": "UTF-8"},
}


def camel(key):
    return "".join(part.capitalize() for part in key.split("_"))


def to_api(value):
    if isinstance(value, dict):
        return {camel(k): to_api(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_api(v) for v in value]
    return value


def build_actions(module):
    actions = []
    for action in module.params["actions"] or []:
        if len(action) != 1 or next(iter(action)) not in ACTION_TYPES:
            module.fail_json(msg=f"Each action needs exactly one key among {sorted(ACTION_TYPES)}: {action}")
        kind, params = next(iter(action.items()))
        actions.append({ACTION_TYPES[kind]: to_api(params or {})})
    return actions


def get_rule(client, module, rule_set, name):
    try:
        return client.describe_receipt_rule(RuleSetName=rule_set, RuleName=name, aws_retry=True)["Rule"]
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code == "RuleDoesNotExist":
            return None
        if code == "RuleSetDoesNotExist":
            if module.params["state"] == "absent":
                return None
            # An earlier task may only have pretended to create the rule set.
            if module.check_mode:
                module.warn(f"Rule set {rule_set} does not exist")
                return None
        module.fail_json_aws(e, msg=f"Failed to describe rule {name}")
    except BotoCoreError as e:
        module.fail_json_aws(e, msg=f"Failed to describe rule {name}")


def normalize(rule):
    return {
        "Actions": [
            {kind: {**ACTION_DEFAULTS.get(kind, {}), **params} for kind, params in action.items()}
            for action in rule.get("Actions", [])
        ],
        "Enabled": rule.get("Enabled", False),
        "Name": rule["Name"],
        "Recipients": sorted(rule.get("Recipients", [])),
        "ScanEnabled": rule.get("ScanEnabled", False),
        "TlsPolicy": rule.get("TlsPolicy", "Optional"),
    }


def call(module, method, msg, **params):
    if module.check_mode:
        return
    try:
        method(aws_retry=True, **params)
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg=msg)


def main():
    argument_spec = dict(
        actions=dict(elements="dict", type="list"),
        after=dict(type="str"),
        enabled=dict(default=True, type="bool"),
        name=dict(required=True, type="str"),
        recipients=dict(default=[], elements="str", type="list"),
        rule_set=dict(required=True, type="str"),
        scan_enabled=dict(default=True, type="bool"),
        state=dict(choices=["present", "absent"], default="present", type="str"),
        tls_policy=dict(choices=["Optional", "Require"], default="Optional", type="str"),
    )
    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        required_if=[("state", "present", ["actions"])],
        supports_check_mode=True,
    )
    client = module.client("ses", retry_decorator=AWSRetry.jittered_backoff())

    name = module.params["name"]
    rule_set = module.params["rule_set"]
    current = get_rule(client, module, rule_set, name)

    if module.params["state"] == "absent":
        if current is None:
            module.exit_json(changed=False)
        call(
            module,
            client.delete_receipt_rule,
            f"Failed to delete rule {name}",
            RuleSetName=rule_set,
            RuleName=name,
        )
        module.exit_json(changed=True)

    desired = normalize(
        {
            "Actions": build_actions(module),
            "Enabled": module.params["enabled"],
            "Name": name,
            "Recipients": module.params["recipients"],
            "ScanEnabled": module.params["scan_enabled"],
            "TlsPolicy": module.params["tls_policy"],
        }
    )

    if current is None:
        params = {"RuleSetName": rule_set, "Rule": desired}
        if module.params["after"]:
            params["After"] = module.params["after"]
        call(
            module,
            client.create_receipt_rule,
            f"Failed to create rule {name}",
            **params,
        )
    elif normalize(current) != desired:
        call(
            module,
            client.update_receipt_rule,
            f"Failed to update rule {name}",
            RuleSetName=rule_set,
            Rule=desired,
        )
    else:
        module.exit_json(changed=False, rule=camel_dict_to_snake_dict(current))

    if module.check_mode:
        module.exit_json(changed=True)
    module.exit_json(changed=True, rule=camel_dict_to_snake_dict(get_rule(client, module, rule_set, name)))


if __name__ == "__main__":
    main()
