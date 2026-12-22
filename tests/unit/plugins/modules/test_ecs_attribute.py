# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils.ecs import AnsibleEcsError
from ansible_collections.community.aws.plugins.modules import ecs_attribute

module_name = "ansible_collections.community.aws.plugins.modules.ecs_attribute"

CLUSTER = "my-cluster"
EC2_ID = "i-0123456789abcdef0"
ARN = "arn:aws:ecs:eu-west-1:123456789012:container-instance/my-cluster/0123456789abcdef"
SUBJECT = f"EC2 instance {EC2_ID} in cluster {CLUSTER}"


class AnsibleExitJson(Exception):
    def __init__(self, kwargs):
        super().__init__()
        self.kwargs = kwargs


class AnsibleFailJson(AnsibleExitJson):
    pass


def _raise(exc_class):
    def raiser(**kwargs):
        raise exc_class(kwargs)

    return raiser


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = dict(state="present", cluster=CLUSTER, ec2_instance_id=EC2_ID, attributes=[])
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    return module


def _instance(attributes=None, **overrides):
    instance = dict(
        containerInstanceArn=ARN,
        ec2InstanceId=EC2_ID,
        status="ACTIVE",
        attributes=[dict(name="ecs.instance-type", value="t3.micro")] + (attributes or []),
    )
    instance.update(overrides)
    return instance


def _attr(name, value=None):
    return dict(name=name, value=value)


def _run(func, *args):
    with pytest.raises(AnsibleExitJson) as exc:
        func(*args)
    return exc.value.kwargs


def _fail(func, *args):
    with pytest.raises(AnsibleFailJson) as exc:
        func(*args)
    return exc.value.kwargs


def _result(attributes):
    return [dict(cluster=CLUSTER, ec2_instance_id=EC2_ID, attributes=attributes)]


# Parsing


def test_parse_attributes_accepts_every_form():
    parsed = ecs_attribute._parse_attributes(
        ["migrated", {"flavor": "test"}, {"name": "color", "value": "blue"}, {"value": "x", "name": "both"}]
    )

    assert parsed == [_attr("migrated"), _attr("flavor", "test"), _attr("color", "blue"), _attr("both", "x")]


def test_parse_attributes_single_key_named_name_is_an_attribute_called_name():
    assert ecs_attribute._parse_attributes([{"name": "foo"}]) == [_attr("name", "foo")]


def test_lone_name_warning_names_the_attribute_and_the_value():
    warnings = ecs_attribute._lone_name_warnings([{"name": "migrated"}])

    assert len(warnings) == 1
    assert "attribute called 'name' with the value 'migrated'" in warnings[0]
    assert "add 'value' set to null, or use 'migrated' as a string" in warnings[0]


def test_lone_name_warning_one_per_item():
    assert len(ecs_attribute._lone_name_warnings([{"name": "a"}, "b", {"name": "c"}])) == 2


@pytest.mark.parametrize(
    "attributes",
    [
        [],
        ["name"],
        [{"flavor": "test"}],
        [{"name": "flavor", "value": "test"}],
        [{"name": "flavor", "value": None}],
        [{"name": 1}],
        [{"name": None}],
        [5, None],
    ],
)
def test_lone_name_no_warning(attributes):
    assert ecs_attribute._lone_name_warnings(attributes) == []


def test_parse_attributes_null_value():
    assert ecs_attribute._parse_attributes([{"flavor": None}, {"name": "x", "value": None}]) == [
        _attr("flavor"),
        _attr("x"),
    ]


def test_parse_attributes_last_duplicate_wins():
    assert ecs_attribute._parse_attributes([{"flavor": "a"}, "other", {"flavor": "b"}]) == [
        _attr("flavor", "b"),
        _attr("other"),
    ]


def test_parse_attributes_empty():
    assert ecs_attribute._parse_attributes([]) == []


@pytest.mark.parametrize(
    "item",
    [{"a": "1", "b": "2"}, {}, {"name": "a", "value": "b", "extra": "c"}, 5, ["a"], None],
)
def test_parse_attributes_bad_format(item):
    with pytest.raises(ValueError, match="Incorrect attribute format"):
        ecs_attribute._parse_attributes([item])


@pytest.mark.parametrize(
    "item", [{"flavor": 1}, {"flavor": True}, {"name": "a", "value": 2}, {1: "a"}, {"name": 1, "value": "a"}]
)
def test_parse_attributes_non_string(item):
    with pytest.raises(ValueError, match="must be strings"):
        ecs_attribute._parse_attributes([item])


def test_parse_attributes_ten_are_accepted():
    assert len(ecs_attribute._parse_attributes([f"attr{i}" for i in range(10)])) == 10


def test_parse_attributes_does_not_limit_the_number():
    assert len(ecs_attribute._parse_attributes([f"attr{i}" for i in range(12)])) == 12


def test_limit_present_more_than_ten_fails(module):
    desired = ecs_attribute._parse_attributes([f"attr{i}" for i in range(11)])

    result = _fail(ecs_attribute._check_attribute_limit, module, desired)

    assert result == dict(
        changed=False, msg="At most 10 attributes can be set on a container instance, 11 were given.", attributes=[]
    )


def test_limit_present_ten_is_accepted(module):
    desired = ecs_attribute._parse_attributes([f"attr{i}" for i in range(10)])

    assert ecs_attribute._check_attribute_limit(module, desired) is None


def test_limit_absent_is_not_applied(module):
    module.params["state"] = "absent"
    desired = ecs_attribute._parse_attributes([f"attr{i}" for i in range(12)])

    assert ecs_attribute._check_attribute_limit(module, desired) is None


def test_parse_attributes_duplicates_count_once():
    assert len(ecs_attribute._parse_attributes([{"a": "1"}] * 12)) == 1


def test_attribute_objects():
    attributes = [_attr("flavor", "test"), _attr("migrated")]

    assert ecs_attribute._attribute_objects(ARN, attributes, True) == [
        dict(targetType="container-instance", targetId=ARN, name="flavor", value="test"),
        dict(targetType="container-instance", targetId=ARN, name="migrated"),
    ]
    assert ecs_attribute._attribute_objects(ARN, attributes, False) == [
        dict(targetType="container-instance", targetId=ARN, name="flavor"),
        dict(targetType="container-instance", targetId=ARN, name="migrated"),
    ]


def test_existing_attributes_only_the_requested_names():
    instance = _instance([_attr("flavor", "test"), dict(name="migrated")])

    assert ecs_attribute._existing_attributes(instance, [_attr("flavor"), _attr("migrated"), _attr("absent")]) == {
        "flavor": "test",
        "migrated": None,
    }


# present


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_no_change(m_update, m_describe, module):
    desired = [_attr("flavor", "test"), _attr("migrated")]
    instance = _instance([_attr("flavor", "test"), dict(name="migrated")])

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, instance, desired)

    assert result == dict(
        changed=False, msg=f"No changes needed for the attributes of {SUBJECT}.", attributes=_result(desired)
    )
    m_update.assert_not_called()
    m_describe.assert_not_called()


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_puts_the_difference_and_reads_back(m_update, m_describe, module):
    client = MagicMock()
    desired = [_attr("flavor", "new"), _attr("migrated"), _attr("same", "1")]
    instance = _instance([_attr("flavor", "old"), _attr("same", "1")])
    m_describe.return_value = [_instance([_attr("flavor", "new"), dict(name="migrated"), _attr("same", "1")])]

    result = _run(ecs_attribute.ensure_present, client, module, instance, desired)

    m_update.assert_called_once_with(
        client,
        CLUSTER,
        [
            dict(targetType="container-instance", targetId=ARN, name="flavor", value="new"),
            dict(targetType="container-instance", targetId=ARN, name="migrated"),
        ],
    )
    m_describe.assert_called_once_with(client, CLUSTER, [ARN])
    assert result["changed"] is True
    assert result["msg"] == f"Updated attributes flavor, migrated of {SUBJECT}."
    assert result["attributes"] == _result([_attr("flavor", "new"), _attr("migrated"), _attr("same", "1")])


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_result_follows_the_order_of_the_request(m_update, m_describe, module):
    desired = [_attr("zeta", "1"), _attr("alpha", "2")]
    m_describe.return_value = [_instance([_attr("alpha", "2"), _attr("zeta", "1")])]

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, _instance(), desired)

    assert result["attributes"] == _result([_attr("zeta", "1"), _attr("alpha", "2")])


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_replaces_a_value_with_none(m_update, m_describe, module):
    instance = _instance([_attr("flavor", "old")])
    m_describe.return_value = [_instance([dict(name="flavor")])]

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, instance, [_attr("flavor")])

    assert result["changed"] is True
    assert result["attributes"] == _result([_attr("flavor")])


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_check_mode(m_update, m_describe, module):
    module.check_mode = True
    desired = [_attr("flavor", "test")]

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, _instance(), desired)

    assert result == dict(
        changed=True,
        msg=f"Check mode: would have updated attributes flavor of {SUBJECT}.",
        attributes=_result(desired),
    )
    m_update.assert_not_called()
    m_describe.assert_not_called()


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_check_mode_no_change(m_update, m_describe, module):
    module.check_mode = True
    desired = [_attr("flavor", "test")]

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, _instance([_attr("flavor", "test")]), desired)

    assert result["changed"] is False
    assert result["msg"].startswith("No changes needed")


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_ten_attributes_in_one_call(m_update, m_describe, module):
    desired = [_attr(f"attr{i}", "v") for i in range(10)]
    m_describe.return_value = [_instance([_attr(a["name"], a["value"]) for a in desired])]

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, _instance(), desired)

    m_update.assert_called_once()
    assert len(m_update.call_args.args[2]) == 10
    assert len(result["attributes"][0]["attributes"]) == 10


@patch(module_name + ".describe_container_instances")
@patch(module_name + ".update_attributes")
def test_present_read_back_of_a_vanished_instance(m_update, m_describe, module):
    m_describe.return_value = []

    result = _run(ecs_attribute.ensure_present, MagicMock(), module, _instance(), [_attr("flavor", "test")])

    assert result["changed"] is True
    assert result["attributes"] == _result([])


# absent


@patch(module_name + ".delete_attributes")
def test_absent_no_change(m_delete, module):
    module.params["state"] = "absent"

    result = _run(ecs_attribute.ensure_absent, MagicMock(), module, _instance(), [_attr("flavor", "test")])

    assert result == dict(
        changed=False, msg=f"No changes needed for the attributes of {SUBJECT}.", attributes=_result([])
    )
    m_delete.assert_not_called()


@patch(module_name + ".delete_attributes")
def test_absent_deletes_by_name_whatever_the_value(m_delete, module):
    module.params["state"] = "absent"
    client = MagicMock()
    instance = _instance([_attr("flavor", "other-value"), dict(name="migrated")])

    result = _run(
        ecs_attribute.ensure_absent, client, module, instance, [_attr("flavor", "test"), _attr("migrated"), _attr("x")]
    )

    m_delete.assert_called_once_with(
        client,
        CLUSTER,
        [
            dict(targetType="container-instance", targetId=ARN, name="flavor"),
            dict(targetType="container-instance", targetId=ARN, name="migrated"),
        ],
    )
    assert result == dict(
        changed=True, msg=f"Deleted attributes flavor, migrated of {SUBJECT}.", attributes=_result([])
    )


@patch(module_name + ".delete_attributes")
def test_absent_check_mode(m_delete, module):
    module.params["state"] = "absent"
    module.check_mode = True

    result = _run(
        ecs_attribute.ensure_absent, MagicMock(), module, _instance([_attr("flavor", "t")]), [_attr("flavor")]
    )

    assert result == dict(
        changed=True,
        msg=f"Check mode: would have deleted attributes flavor of {SUBJECT}.",
        attributes=_result([]),
    )
    m_delete.assert_not_called()


@patch(module_name + ".delete_attributes")
def test_absent_ten_attributes_in_one_call(m_delete, module):
    module.params["state"] = "absent"
    names = [f"attr{i}" for i in range(10)]
    instance = _instance([_attr(name, "v") for name in names])

    _run(ecs_attribute.ensure_absent, MagicMock(), module, instance, [_attr(name) for name in names])

    m_delete.assert_called_once()
    assert len(m_delete.call_args.args[2]) == 10


# Missing instance and status


def test_instance_not_found_absent_is_unchanged_with_a_warning(module):
    module.params["state"] = "absent"

    result = _run(ecs_attribute._instance_not_found, module)

    assert result["changed"] is False
    assert result["attributes"] == []
    assert "was not found" in result["msg"]
    module.warn.assert_called_once_with(result["msg"])


def test_instance_not_found_present_fails(module):
    result = _fail(ecs_attribute._instance_not_found, module)

    assert result["changed"] is False
    assert result["attributes"] == []
    assert "was not found" in result["msg"]
    module.warn.assert_not_called()


@pytest.mark.parametrize("status", ["ACTIVE", "DRAINING", "REGISTERING", None])
def test_status_check_usable(status, module):
    assert ecs_attribute._container_instance_status_check(module, _instance(status=status)) is None


@pytest.mark.parametrize("status", ["DEREGISTERING", "REGISTRATION_FAILED"])
def test_status_check_unusable_present_fails(status, module):
    result = _fail(ecs_attribute._container_instance_status_check, module, _instance(status=status))

    assert result["changed"] is False
    assert result["attributes"] == []
    assert status in result["msg"]


@pytest.mark.parametrize("status", ["DEREGISTERING", "REGISTRATION_FAILED"])
def test_status_check_unusable_absent_is_unchanged(status, module):
    module.params["state"] = "absent"

    result = _run(ecs_attribute._container_instance_status_check, module, _instance(status=status))

    assert result["changed"] is False
    assert result["attributes"] == []
    assert status in result["msg"]


# main


@pytest.fixture(name="main_module")
def fixture_main_module(module):
    with patch(module_name + ".AnsibleAWSModule", return_value=module):
        yield module


@patch(module_name + ".find_container_instance")
def test_main_parse_error(m_find, main_module):
    main_module.params["attributes"] = [{"a": "1", "b": "2"}]

    result = _fail(ecs_attribute.main)

    assert result["changed"] is False
    assert result["attributes"] == []
    assert "Incorrect attribute format" in result["msg"]
    m_find.assert_not_called()


@patch(module_name + ".update_attributes")
@patch(module_name + ".describe_container_instances")
@patch(module_name + ".find_container_instance")
def test_main_warns_about_a_lone_name_key(m_find, m_describe, m_update, main_module):
    main_module.params["attributes"] = [{"name": "migrated"}]
    m_find.return_value = _instance()
    m_describe.return_value = [_instance([_attr("name", "migrated")])]

    result = _run(ecs_attribute.main)

    main_module.warn.assert_called_once()
    assert "attribute called 'name' with the value 'migrated'" in main_module.warn.call_args.args[0]
    assert result["attributes"] == _result([_attr("name", "migrated")])


@patch(module_name + ".find_container_instance")
def test_main_no_warning_for_the_other_forms(m_find, main_module):
    main_module.params["attributes"] = [{"flavor": "test"}, "migrated", {"name": "color", "value": "blue"}]
    m_find.return_value = _instance([_attr("flavor", "test"), dict(name="migrated"), _attr("color", "blue")])

    _run(ecs_attribute.main)

    main_module.warn.assert_not_called()


@patch(module_name + ".update_attributes")
@patch(module_name + ".describe_container_instances")
@patch(module_name + ".find_container_instance")
def test_main_present(m_find, m_describe, m_update, main_module):
    main_module.params["attributes"] = [{"flavor": "test"}, "migrated"]
    m_find.return_value = _instance()
    m_describe.return_value = [_instance([_attr("flavor", "test"), dict(name="migrated")])]

    result = _run(ecs_attribute.main)

    m_find.assert_called_once_with(main_module.client.return_value, CLUSTER, EC2_ID)
    assert result["changed"] is True
    assert result["attributes"] == _result([_attr("flavor", "test"), _attr("migrated")])


@patch(module_name + ".delete_attributes")
@patch(module_name + ".find_container_instance")
def test_main_absent(m_find, m_delete, main_module):
    main_module.params["state"] = "absent"
    main_module.params["attributes"] = ["migrated"]
    m_find.return_value = _instance([dict(name="migrated")])

    result = _run(ecs_attribute.main)

    assert result["changed"] is True
    assert result["attributes"] == _result([])
    m_delete.assert_called_once()


@pytest.mark.parametrize("state,exception", [("present", AnsibleFailJson), ("absent", AnsibleExitJson)])
@patch(module_name + ".find_container_instance", return_value=None)
def test_main_instance_not_found(m_find, state, exception, main_module):
    main_module.params["state"] = state
    main_module.params["attributes"] = ["migrated"]

    with pytest.raises(exception) as exc:
        ecs_attribute.main()

    assert exc.value.kwargs["changed"] is False
    assert exc.value.kwargs["attributes"] == []


@patch(module_name + ".update_attributes")
@patch(module_name + ".find_container_instance")
def test_main_present_more_than_ten_fails_before_any_call(m_find, m_update, main_module):
    main_module.params["attributes"] = [f"attr{i}" for i in range(11)]

    result = _fail(ecs_attribute.main)

    assert "At most 10 attributes" in result["msg"]
    m_find.assert_not_called()
    m_update.assert_not_called()


@patch(module_name + ".delete_attributes")
@patch(module_name + ".find_container_instance")
def test_main_absent_deletes_the_existing_ones_of_a_long_list(m_find, m_delete, main_module):
    main_module.params["state"] = "absent"
    main_module.params["attributes"] = [f"attr{i}" for i in range(12)]
    m_find.return_value = _instance([dict(name="attr3"), dict(name="attr11")])

    result = _run(ecs_attribute.main)

    assert result["changed"] is True
    assert result["msg"] == f"Deleted attributes attr3, attr11 of {SUBJECT}."
    m_delete.assert_called_once()
    assert [item["name"] for item in m_delete.call_args.args[2]] == ["attr3", "attr11"]


@patch(module_name + ".find_container_instance")
def test_main_unusable_instance(m_find, main_module):
    main_module.params["attributes"] = ["migrated"]
    m_find.return_value = _instance(status="DEREGISTERING")

    result = _fail(ecs_attribute.main)

    assert "DEREGISTERING" in result["msg"]


@patch(module_name + ".find_container_instance")
def test_main_aws_error(m_find, main_module):
    main_module.params["attributes"] = ["migrated"]
    m_find.side_effect = AnsibleEcsError(message="boom")
    main_module.fail_json_aws_error.side_effect = AnsibleFailJson({})

    with pytest.raises(AnsibleFailJson):
        ecs_attribute.main()

    main_module.fail_json_aws_error.assert_called_once_with(m_find.side_effect)


def test_main_connection_error(main_module):
    main_module.params["attributes"] = ["migrated"]
    error = botocore.exceptions.BotoCoreError()
    main_module.client.side_effect = error
    main_module.fail_json_aws.side_effect = AnsibleFailJson({})

    with pytest.raises(AnsibleFailJson):
        ecs_attribute.main()

    main_module.fail_json_aws.assert_called_once_with(error, msg="Failed to connect to AWS.")
