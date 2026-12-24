"""在已连接的 aiokafka 客户端上读取 Kafka Metadata v10 的集群和主题身份。"""

from __future__ import annotations

import asyncio
import base64
import struct
from typing import Any

from aiokafka.protocol.api import Request, RequestStruct, Response
from aiokafka.protocol.types import (
    Boolean,
    CompactArray,
    CompactString,
    Int16,
    Int32,
    Int64,
    Schema,
    TaggedFields,
)


# aiokafka 0.14 的 Metadata 构造器只到 v5。复用其协商、连接和灵活头，
# 固定 v10 以获取 TopicId；UUID 两个有符号长整数按网络字节序原样还原。
class _MetadataResponse(Response):  # type: ignore[misc]
    API_KEY = 3
    API_VERSION = 10
    SCHEMA = Schema(
        ("throttle_ms", Int32),
        (
            "brokers",
            CompactArray(
                ("node", Int32),
                ("host", CompactString("utf-8")),
                ("port", Int32),
                ("rack", CompactString("utf-8")),
                ("tags", TaggedFields),
            ),
        ),
        ("cluster_id", CompactString("utf-8")),
        ("controller", Int32),
        (
            "topics",
            CompactArray(
                ("error", Int16),
                ("name", CompactString("utf-8")),
                ("hi", Int64),
                ("lo", Int64),
                ("internal", Boolean),
                (
                    "partitions",
                    CompactArray(
                        ("error", Int16),
                        ("index", Int32),
                        ("leader", Int32),
                        ("epoch", Int32),
                        ("replicas", CompactArray(Int32)),
                        ("isr", CompactArray(Int32)),
                        ("offline", CompactArray(Int32)),
                        ("tags", TaggedFields),
                    ),
                ),
                ("operations", Int32),
                ("tags", TaggedFields),
            ),
        ),
        ("operations", Int32),
        ("tags", TaggedFields),
    )


class _MetadataRequest(RequestStruct):  # type: ignore[misc]
    API_KEY = 3
    API_VERSION = 10
    FLEXIBLE_VERSION = True
    RESPONSE_TYPE = _MetadataResponse
    SCHEMA = Schema(
        (
            "topics",
            CompactArray(
                ("hi", Int64),
                ("lo", Int64),
                ("name", CompactString("utf-8")),
                ("tags", TaggedFields),
            ),
        ),
        ("allow_auto_create", Boolean),
        ("cluster_ops", Boolean),
        ("topic_ops", Boolean),
        ("tags", TaggedFields),
    )


class _Describe(Request[_MetadataRequest]):  # type: ignore[misc]
    API_KEY = 3

    def __init__(self, topic: str) -> None:
        self.topic = topic

    def build(self, request_struct_class: type[_MetadataRequest]) -> _MetadataRequest:
        return request_struct_class([(0, 0, self.topic, {})], False, False, False, {})


async def topic_identity(client: Any, topic: str) -> tuple[str, str]:
    """仅接受 Broker 对指定主题返回的唯一有效代次，不触发建主题。"""
    async with asyncio.timeout(5):
        node = client.get_random_node()
        if node is None:
            raise RuntimeError("Kafka metadata broker unavailable")
        response = await client.send(node, _Describe(topic))
    cluster = response.cluster_id
    if not isinstance(cluster, str) or not cluster.strip() or len(response.topics or ()) != 1:
        raise RuntimeError("Kafka identity unavailable")
    error, name, hi, lo, internal, partitions, _, _ = response.topics[0]
    if error or name != topic or internal or not (hi or lo) or not partitions:
        raise RuntimeError(f"Kafka topic identity unavailable: {topic} error={error}")
    token = base64.urlsafe_b64encode(struct.pack(">qq", hi, lo)).decode("ascii").rstrip("=")
    return cluster, token
