# Copyright (c) 2024 Golioth, Inc.
#
# SPDX-License-Identifier: Apache-2.0

import logging
import pytest
import datetime
import trio

LOGGER = logging.getLogger(__name__)

LOG_FETCH_POLLING_LIMIT = datetime.timedelta(seconds=60)

pytestmark = pytest.mark.anyio

async def test_hello(board, device):
    # Set Golioth credential
    golioth_cred = (await device.credentials.list())[0]
    await board.set_golioth_psk_credentials(golioth_cred.identity, golioth_cred.key)

    # Record timestamp and wait for fourth hello message
    start = datetime.datetime.now(datetime.UTC)
    await board.wait_for_regex_in_line('.*Sending hello! 3', timeout_s=90.0)

    # Fetch logs

    expected = {f"Sending hello! {i}" for i in range(3)}
    log_fetch_start = datetime.datetime.now(datetime.UTC)

    while True:
        end = datetime.datetime.now(datetime.UTC)

        logs = await device.get_logs(
            {
                "start": start.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "end": end.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "module": "hello",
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
