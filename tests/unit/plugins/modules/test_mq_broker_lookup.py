# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock

import pytest

from ansible_collections.community.aws.plugins.modules import mq_broker
from ansible_collections.community.aws.plugins.modules import mq_broker_info


@pytest.mark.parametrize("module_under_test", [mq_broker, mq_broker_info])
def test_get_broker_id_searches_every_page(module_under_test):
    conn = MagicMock()
    conn.get_paginator.return_value.paginate.return_value = [
        {"BrokerSummaries": [{"BrokerName": "first", "BrokerId": "b-1"}]},
        {"BrokerSummaries": [{"BrokerName": "second", "BrokerId": "b-2"}]},
    ]
    module = MagicMock()
    module.params = {"broker_name": "second"}

    assert module_under_test.get_broker_id(conn, module) == "b-2"
    conn.get_paginator.assert_called_once_with("list_brokers")


@pytest.mark.parametrize("module_under_test", [mq_broker, mq_broker_info])
def test_get_broker_id_returns_none_for_unknown_name(module_under_test):
    conn = MagicMock()
    conn.get_paginator.return_value.paginate.return_value = [{"BrokerSummaries": []}]
    module = MagicMock()
    module.params = {"broker_name": "missing"}

    assert module_under_test.get_broker_id(conn, module) is None
