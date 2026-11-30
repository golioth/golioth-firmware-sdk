import datetime
import logging
import pytest
import trio

LOGGER = logging.getLogger(__name__)

LOG_FETCH_POLLING_LIMIT = datetime.timedelta(seconds=60)

pytestmark = pytest.mark.anyio

async def test_hello(shell, device, build_conf):
    await trio.sleep(2)

    # Set Golioth credential

    golioth_cred = (await device.credentials.list())[0]
    credentials_tag = build_conf['CONFIG_GOLIOTH_COAP_CLIENT_CREDENTIALS_TAG']

    # Deactivate modem to allow credentials modification
    shell.exec_command(f"nrf_modem_at AT+CFUN=4", timeout=10.0)

    # List all credentials
    shell.exec_command(f"nrf_modem_at AT%CMNG=1,{credentials_tag}")

    # PSK-ID
    shell.exec_command(f"nrf_modem_at AT%CMNG=3,{credentials_tag},4")  # Delete
    shell.exec_command(f"nrf_modem_at AT%CMNG=0,{credentials_tag},4,{golioth_cred.identity}")

    # PSK
    shell.exec_command(f"nrf_modem_at AT%CMNG=3,{credentials_tag},3")  # Delete
    shell.exec_command(f"nrf_modem_at AT%CMNG=0,{credentials_tag},3,{golioth_cred.key.encode('ascii').hex()}")

    # Reboot to take effect
    shell._device.clear_buffer()
    shell._device.write('kernel reboot cold\n\n'.encode())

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
