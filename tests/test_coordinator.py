"""Test quota polling without Home Assistant."""

from importlib import import_module
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from o2pkg.client import O2CloudConnectionError, O2CloudTimeoutError


class UpdateFailed(Exception):
    """Stand-in for Home Assistant's update failure."""


@pytest.mark.parametrize(
    "error",
    [
        O2CloudConnectionError(
            "Connection error: Timeout while contacting DNS servers"
        ),
        O2CloudTimeoutError("Request timeout"),
    ],
)
async def test_quota_network_failure_is_delegated_to_home_assistant(error, caplog):
    with patch.dict(
        "sys.modules",
        {
            "homeassistant.core": SimpleNamespace(HomeAssistant=object),
            "homeassistant.exceptions": SimpleNamespace(
                ConfigEntryAuthFailed=PermissionError
            ),
            "homeassistant.helpers.update_coordinator": SimpleNamespace(
                DataUpdateCoordinator=type(
                    "DataUpdateCoordinator", (), {"__init__": lambda *a, **kw: None}
                ),
                UpdateFailed=UpdateFailed,
            ),
        },
    ):
        coordinator_cls = import_module("o2pkg.coordinator").O2CloudCoordinator

    client = SimpleNamespace(get_storage_space=AsyncMock(side_effect=error))
    coordinator = coordinator_cls(object(), client, SimpleNamespace(options={}))

    with pytest.raises(UpdateFailed) as failure:
        await coordinator._async_update_data()

    assert str(failure.value) == str(error)
    assert failure.value.__cause__ is error
    assert coordinator.is_session_valid
    assert not caplog.records
