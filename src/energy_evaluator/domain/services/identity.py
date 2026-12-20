"""评价事件身份和结算精度。"""

import json
from hashlib import sha256

CURRENCY_DIGITS = {"CNY": 2, "USD": 2, "EUR": 2, "HKD": 2, "JPY": 0, "KWD": 3}


def digest(*values: str) -> str:
    return sha256(
        json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
