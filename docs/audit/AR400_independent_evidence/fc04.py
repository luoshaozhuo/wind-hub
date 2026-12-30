"""仅在隔离 G2 响应端注入 FC04 异常。"""

import os
import time
from pathlib import Path

if os.getpid() == 1:
    from industrial_gateway.infrastructure.adapters.inbound.modbus.server import (
        DeviceModbusServer,
        ExcCodes,
    )

    orig = DeviceModbusServer._handle_access
    control = Path("/tmp/exception400")

    async def inject(self, function_code, *args, **kwargs):
        if (
            function_code == 4
            and any(x.device_id == "WTG_SIM01" for x in self._by_area["input"])
            and control.exists()
        ):
            mode = control.read_text().strip()
            if mode == "once":
                control.unlink()
            with open("/tmp/injections", "a") as out:
                print(time.time_ns(), mode, file=out)
            return ExcCodes.DEVICE_FAILURE
        return await orig(self, function_code, *args, **kwargs)

    DeviceModbusServer._handle_access = inject
