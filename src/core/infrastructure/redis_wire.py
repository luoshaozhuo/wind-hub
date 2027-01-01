"""设备帧原子比较、质量合并和 RESP 编码。"""

import asyncio

import msgspec

from contracts.redis_frame import Frame

# 只复用常用字节长度的 RESP 头，不缓存负载、密钥或会话。
BULK_HEADERS = tuple(f"${size}\r\n".encode("ascii") for size in range(1025))


def redis_command(*parts: str | bytes) -> bytes:
    chunks = [f"*{len(parts)}\r\n".encode("ascii")]
    append = chunks.append
    for part in parts:
        raw = part if isinstance(part, bytes) else part.encode("utf-8")
        size = len(raw)
        append(BULK_HEADERS[size] if size < len(BULK_HEADERS) else f"${size}\r\n".encode("ascii"))
        append(raw)
        append(b"\r\n")
    return b"".join(chunks)


def merge(old: Frame | None, new: Frame, now: int) -> tuple[Frame, int]:
    """同一设备调度单元原子裁决；质量水位与可读值分别到期。"""
    if old is not None and (old.task, old.table, old.level) != (new.task, new.table, new.level):
        return old, -1
    if new.block:
        b = new.block
        if b.expiry <= now or b.at // 1000 > now:
            return new, 0
        if not old:
            return new, 1
        if old.block:
            if old.block.layout != b.layout:
                return old, -1
            if old.block.at > b.at:
                return old, 0
            if old.block.at == b.at:
                return old, 2 if msgspec.msgpack.encode(old) == msgspec.msgpack.encode(new) else -1
            return new, 1
    rows = {c.point: c for c in old.expanded() if c.until > now} if old else {}
    changed = False
    for c in new.expanded():
        if c.expiry <= now or c.at // 1000 > now:
            return new, 0
        prior = rows.get(c.point)
        if prior:
            if (prior.index, prior.business, prior.unit) != (c.index, c.business, c.unit):
                return new, -1
            if prior.watermark > c.at:
                return new, 0
            if prior.watermark == c.at:
                if prior.quality != c.quality or (
                    prior.at == c.at
                    and (type(prior.value) is not type(c.value) or prior.value != c.value)
                ):
                    return new, -1
                continue
            if c.quality != "good" and prior.expiry > now and prior.value is not None:
                c = msgspec.structs.replace(
                    prior,
                    quality=c.quality,
                    expiry=min(prior.expiry, c.expiry),
                    watermark=c.at,
                    until=c.until,
                )
        rows[c.point] = c
        changed = True
    if not changed:
        return new, 2
    if not old or (new.block and len(rows) == new.width):
        return new, 1
    return msgspec.structs.replace(new, block=None, cells=tuple(rows.values())), 1


async def read_bulk(reader: asyncio.StreamReader) -> bytes | None:
    line = await reader.readline()
    if not line.startswith(b"$"):
        raise ConnectionError("Redis 读取失败")
    n = int(line[1:])
    if n == -1:
        return None
    if not 0 <= n <= 1048576:
        raise ValueError("Redis 帧越界")
    raw = await reader.readexactly(n + 2)
    if raw[-2:] != b"\r\n":
        raise ConnectionError("Redis 数据截断")
    return raw[:-2]


DEVICE_GATE = b"""
local t=redis.call('TIME')
local now=t[1]*1000+math.floor(t[2]/1000)
if redis.call('GET',KEYS[1])~=ARGV[1] or redis.call('GET',KEYS[2])~=KEYS[1] then
    return redis.error_reply('STALE_SESSION')
end
local start=3
if ARGV[4]~='' then
    if redis.call('GET',KEYS[3])~=ARGV[4] then return redis.error_reply('STALE_GENERATION') end
    start=4
end
if now<tonumber(ARGV[2]) or now>=tonumber(ARGV[3]) or #KEYS-start+1>16 then
    return redis.error_reply('GRANT_OR_LIMIT')
end
if #KEYS==2 then
    if not redis.acl_check_cmd('SET',KEYS[1],ARGV[1]) or
       not redis.acl_check_cmd('CLIENT','REPLY','SKIP') then
        return redis.error_reply('WRITE_REVOKED')
    end
    for i=5,#ARGV do
        if not redis.acl_check_cmd('SET',ARGV[i],ARGV[1]) then
            return redis.error_reply('WRITE_REVOKED')
        end
    end
    return redis.status_reply('READY')
end
local out={}
for i=start,#KEYS do
    local p=(i-start)*3+5
    local v=ARGV[p]
    local h=string.sub(v,1,69)
    local old=redis.call('GETRANGE',KEYS[i],0,68)
    local code=1
    if #h~=69 or (#old>0 and #old~=69) then
        return redis.error_reply('FRAME_HEADER')
    elseif tonumber(string.sub(h,2,18))>now or tonumber(ARGV[p+2])<=now then
        code=0
    elseif #old>0 and string.sub(h,1,1)=='F' and
           (string.sub(old,1,1)=='F' or
            (string.sub(old,1,1)=='P' and string.sub(old,2,21)<string.sub(h,2,21))) then
        local a,b=string.sub(old,2,21),string.sub(h,2,21)
        if string.sub(old,38,53)~=string.sub(h,38,53) then code=-1
        elseif a>b then code=0
        elseif a==b then code=old==h and 2 or -1 end
    elseif old~=ARGV[p+1] then
        code=redis.call('GET',KEYS[i]) or false
    end
    if code==1 then
        redis.call('SET',KEYS[i],v,'PXAT',tostring(tonumber(string.sub(h,22,37))))
    end
    out[i-start+1]=code
end
redis.call('PEXPIRE',KEYS[1],86400000)
redis.call('PEXPIRE',KEYS[2],86400000)
return out
"""
