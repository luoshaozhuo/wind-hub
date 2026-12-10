"""领域异常。"""


class DeviceStateError(ValueError):
    """设备输入、能力模型或安全过渡不可证明有效。"""
