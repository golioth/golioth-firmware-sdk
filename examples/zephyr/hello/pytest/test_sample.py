import datetime
import logging
import pytest
import trio

LOGGER = logging.getLogger(__name__)

LOG_FETCH_POLLING_LIMIT = datetime.timedelta(seconds=60)

pytestmark = pytest.mark.anyio

async def test_hello(shell, device, wifi_ssid, wifi_psk):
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
    shell._device.readlines_until(regex=".*Sending hello! 3", timeout=110.0)

    # Fetch logs

    expected = {f"Sending hello! {i}" for i in range(3)}
    log_fetch_start = datetime.datetime.now(datetime.UTC)

    while True:
        end = datetime.datetime.now(datetime.UTC)

        logs = await device.get_logs(
            {
                "start": start.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "end": end.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "module": "hello_zephyr",
            }
        )

        missing = expected - {m.message for m in logs}
        if not missing:
            break

        elapsed = datetime.datetime.now(datetime.UTC) - log_fetch_start
        if elapsed >= LOG_FETCH_POLLING_LIMIT:
            break

        await trio.sleep(1)

    # Test logs received from server

    LOGGER.info("Log messages on server:")
    for m in logs:
        LOGGER.info(m.message)

    assert not missing, f"Missing on server: {sorted(missing)}"
