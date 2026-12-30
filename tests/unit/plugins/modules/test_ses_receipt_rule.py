# -*- coding: utf-8 -*-

# Copyright (c) 2026 Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

import pytest

from ansible_collections.community.aws.plugins.modules.ses_receipt_rule import normalize


@pytest.mark.parametrize(
    "kind,params,default",
    [
        ("LambdaAction", {"FunctionArn": "arn"}, {"InvocationType": "Event"}),
        ("SNSAction", {"TopicArn": "arn"}, {"Encoding": "UTF-8"}),
    ],
)
def test_normalize_action_defaults(kind, params, default):
    omitted = normalize({"Name": "rule", "Actions": [{kind: params}]})
    explicit = normalize({"Name": "rule", "Actions": [{kind: {**params, **default}}]})
    assert omitted == explicit


def test_normalize_keeps_explicit_values():
    action = {"SNSAction": {"TopicArn": "arn", "Encoding": "Base64"}}
    assert normalize({"Name": "rule", "Actions": [action]})["Actions"] == [action]
