import datetime
import logging

import pytest
import trio

from golioth import LogLevel

LOGGER = logging.getLogger(__name__)

LOG_FETCH_POLLING_LIMIT = datetime.timedelta(seconds=60)

pytestmark = pytest.mark.anyio

async def test_logging(shell, device, wifi_ssid, wifi_psk):
    await trio.sleep(2)

    # Set Golioth credential

    golioth_cred = (await device.credentials.list())[0]
    shell.exec_command(f"settings set golioth/psk-id {golioth_cred.identity}")
    shell.exec_command(f"settings set golioth/psk {golioth_cred.key}")

    # Set WiFi credential

    if wifi_ssid is not None and wifi_psk is not None:
        shell.exec_command(f"wifi cred add -k 1 -s \"{wifi_ssid}\" -p \"{wifi_psk}\"")
        shell.exec_command("wifi cred auto_connect")

    # Record timestamp and wait for fourth hello message

    start = datetime.datetime.now(datetime.UTC)
    shell._device.readlines_until(regex=".*Debug info! 2", timeout=90.0)

    # Fetch logs

    expected = {
        (LogLevel.DBG, "main: Debug info! 0"),
        (LogLevel.DBG, "func_1: Log 1: 0"),
        (LogLevel.DBG, "func_2: Log 2: 0"),
        (LogLevel.WRN, "Warn: 0"),
        (LogLevel.ERR, "Err: 0"),
        # A current known issue is that hexdump doesn't include second line on cloud
        # logs. We still test for this message and verify INF type is working.
        (LogLevel.INF, "Counter hexdump"),
    }
    log_fetch_start = datetime.datetime.now(datetime.UTC)

    while True:
        end = datetime.datetime.now(datetime.UTC)

        logs = await device.get_logs(
            {
                "start": start.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "end": end.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "module": "golioth_logging",
            }
        )

        missing = expected - {(m.level, m.message) for m in logs}
        if not missing:
            break

        elapsed = datetime.datetime.now(datetime.UTC) - log_fetch_start
        if elapsed >= LOG_FETCH_POLLING_LIMIT:
            break

        await trio.sleep(1)

    # Test logs received from server

    LOGGER.info("Log messages on server:")
    for m in logs:
        LOGGER.info(f"<{m.level.name}> {m.message}")

    missing_logs = sorted(f"<{level.name}> {message}" for level, message in missing)
    assert not missing_logs, f"Missing on server: {missing_logs}"
