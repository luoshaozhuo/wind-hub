"""仅供独立服务进程在加载配置、创建事件循环和连接之前调用。"""

import gc
import threading

_initialized = False


def freeze_startup_objects() -> None:
    """只冻结启动基线。热更新不得重新冻结，避免旧任务的引用环永久存活。"""
    global _initialized
    if _initialized or not gc.isenabled():
        return
    if threading.current_thread() is not threading.main_thread() or threading.active_count() != 1:
        return
    _initialized = True
    gc.collect(2)
    gc.freeze()
