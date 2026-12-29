"""单一独立进程记录唤醒延迟和已知 PID 的只读调度统计。不向服务发送请求。"""
import sys,time
from pathlib import Path
p=Path('/proc')/sys.argv[1]
root=Path('/sys/fs/cgroup')/(p/'cgroup').read_text().split('::')[-1].strip().lstrip('/')
due=time.monotonic_ns()
try:
 while (p/'schedstat').exists():
  now=time.monotonic_ns()
  cpu=dict(l.split() for l in (root/'cpu.stat').read_text().splitlines())
  print(time.time_ns(),now,now-due,(p/'schedstat').read_text().strip(),cpu['nr_throttled'],cpu['throttled_usec'],(p/'statm').read_text().split()[1])
  due+=50000000
  time.sleep(max(0,(due-time.monotonic_ns())/1e9))
except (FileNotFoundError,ProcessLookupError):pass
