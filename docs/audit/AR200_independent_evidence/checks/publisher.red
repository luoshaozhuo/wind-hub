.................F                                                       [100%]
=================================== FAILURES ===================================
_______________________ test_storage_capacity_publisher ________________________

kafka_stack = (R5Stack(project='wind-hub-r5-a3336729', nats='nats://127.0.0.1:36009', redis='127.0.0.1:35899', tdengine_rest='127.0....', kafka='127.0.0.1:33481', nats_monitor_port=58879), 'windhub.e2e.history.publisher.ecbefaddf6e044189b9701bf90dac0c8')

    @pytest.mark.asyncio
    async def test_storage_capacity_publisher(kafka_stack: tuple[R5Stack, str]) -> None:
        """测量真实 broker 全副本幂等 ACK，不以入队完成或 Storage 持久化代替。"""
        stack, topic = kafka_stack
        max_inflight = int(os.environ.get("STORAGE_WIDE_PRODUCER_MAX_INFLIGHT", "64"))
        if max_inflight not in {64, 128, 256}:
            raise ValueError("STORAGE_WIDE_PRODUCER_MAX_INFLIGHT must be 64, 128, or 256")
        result_dir = Path(os.environ.get("STORAGE_WIDE_RESULT_DIR", "/tmp"))
        result_dir = result_dir / uuid.uuid4().hex
        result_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        result_path = result_dir / f"publisher_{max_inflight}.json"

        # 与 Storage 容量用例相同：同周期的 500 点不可变 JSON 片段在计时前编码。
        # 冻结设计 §8.10.1.6：points 为按 UTF-8 point_id 升序的七成员对象数组。
        point_payloads = tuple(
            json.dumps(
                [
                    {
                        "point_id": point_id,
                        "sample_id": f"s{index:03d}",
                        "business_point_id": None,
                        "unit": None,
                        "quality": "good",
                        "value_type": "f64",
                        "value": _wide_value(index, cycle),
                    }
                    for index, point_id in enumerate(_POINT_IDS)
                ],
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode()
            for cycle in range(_CYCLES)
        )
        sample_start_us = (int(datetime.now(UTC).timestamp() * 1000) + 1000) * 1000
        producer = AIOKafkaProducer(
            bootstrap_servers=stack.kafka,
            acks="all",
            enable_idempotence=True,
            linger_ms=5,
            max_batch_size=1048576,
        )
        pending: dict[asyncio.Future[RecordMetadata], tuple[float, int]] = {}
        confirmed_offsets: set[int] = set()
        ack_latencies: list[float] = []
        acknowledged_rows = 0
        published_payload_bytes = 0
        peak_pending = 0
        encoding_seconds = enqueue_seconds = 0.0
        cpu_start = time.process_time()
        verified_samples = 0

        def collect(done: set[asyncio.Future[RecordMetadata]]) -> None:
            nonlocal acknowledged_rows, published_payload_bytes
            for receipt in done:
                confirmation = receipt.result()
                send_started, size = pending.pop(receipt)
                assert confirmation.topic == topic and confirmation.partition == 0
                assert confirmation.offset >= 0 and confirmation.offset not in confirmed_offsets
                confirmed_offsets.add(confirmation.offset)
                # 采用观察到回执的时刻，包含入队和调度等待。
                ack_latencies.append(time.perf_counter() - send_started)
                acknowledged_rows += 1
                published_payload_bytes += size

        await producer.start()
        started_at = time.monotonic()
        try:
            for sequence in range(_DEVICE_COUNT * _CYCLES):
                encoding_start = time.perf_counter()
                device = _DEVICES[sequence % _DEVICE_COUNT]
                cycle = sequence // _DEVICE_COUNT
                sample_time_us = sample_start_us + cycle * 100_000
                sample_time = (
                    datetime.fromtimestamp(sample_time_us // 1_000_000, UTC)
                    .replace(microsecond=sample_time_us % 1_000_000)
                    .isoformat(timespec="microseconds")
                    .replace("+00:00", "Z")
                )
                batch_id = f"capacity-{cycle}"
                record_id = wire_record_id(
                    batch_id=batch_id,
                    data_level="protocol",
                    wind_farm_id=_WIND_FARM_ID,
                    device_id=device,
                    device_config_id=_DEVICE_CONFIG_ID,
                    point_table_id=_POINT_TABLE_ID,
                )
                raw = (
                    b'{"schema_version":3,"record_id":'
                    + json.dumps(record_id).encode()
                    + b',"batch_id":'
                    + json.dumps(batch_id).encode()
                    + b',"wind_farm_id":'
                    + json.dumps(_WIND_FARM_ID).encode()
                    + b',"collector_id":"capacity","task_id":"capacity",'
                    + b'"device_id":'
                    + json.dumps(device).encode()
                    + b',"device_type":"wind_turbine","device_config_id":'
                    + json.dumps(_DEVICE_CONFIG_ID).encode()
                    + b',"point_table_id":'
                    + json.dumps(_POINT_TABLE_ID).encode()
                    + b',"data_level":"protocol","sample_time":'
                    + json.dumps(sample_time).encode()
                    + b',"publish_time":'
                    + json.dumps(sample_time).encode()
                    + b',"points":'
                    + point_payloads[cycle]
                    + b"}"
                )
                if device in {_DEVICES[0], _DEVICES[-1]} and cycle in {0, _CYCLES - 1}:
>                   _verify_sample(raw, device=device, cycle=cycle, sample_time_us=sample_time_us)

tests/storage_service/ingestion/test_storage_capacity_publisher.py:202:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tests/storage_service/ingestion/test_storage_capacity_publisher.py:80: in _verify_sample
    record = WideRecord.from_wire(raw, physical_points=_POINT_IDS)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
src/storage_service/domain/wide_record.py:47: in from_wire
    return cls.from_ordered(OrderedRecord.decode(raw), tuple(physical_points))
                            ^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

cls = <class 'core.domain.ordered_record.OrderedRecord'>
raw = b'{"schema_version":3,"record_id":"rec_8f6296902342f899cbb1c7f592eba94487f5885ae1ba05119c4f2b557d8b56db","batch_id":"c...int_499","sample_id":"s499","business_point_id":null,"unit":null,"quality":"good","value_type":"f64","value":499.25}]}'

    @classmethod
    def decode(cls, raw: bytes) -> OrderedRecord:
        if not raw.startswith(PREFIX) or not 6 < len(raw) <= MAX_BYTES:
>           raise ValueError("无效 Kafka 有序记录")
E           ValueError: 无效 Kafka 有序记录

src/core/domain/ordered_record.py:63: ValueError
=============================== warnings summary ===============================
../miniconda3/envs/wind-hub/lib/python3.12/site-packages/starlette/testclient.py:37
  /home/luo/miniconda3/envs/wind-hub/lib/python3.12/site-packages/starlette/testclient.py:37: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = typing.Callable[[], typing.ContextManager[anyio.abc.BlockingPortal]]

tests/contracts/test_kafka_wire_codec_performance.py::test_kafka_binary_encode_and_storage_validation_baseline
  tests/contracts/test_kafka_wire_codec_performance.py:47: PytestWarning: record_property is incompatible with junit_family 'xunit2' (use 'legacy' or 'xunit1')
    def test_kafka_binary_encode_and_storage_validation_baseline(record_property: Any) -> None:

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
-------------- generated xml file: /tmp/ar200/candidate/perf.xml ---------------
1 failed, 17 passed, 795 deselected, 2 warnings in 620.71s (0:10:20)
