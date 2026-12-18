-- inst_broker
CREATE TABLE inst_broker (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 type TEXT NOT NULL CHECK(type='nats'),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
 description TEXT
) STRICT;

-- inst_dev_ext_ads
CREATE TABLE "inst_dev_ext_ads" (device_id TEXT PRIMARY KEY,
target_net_id TEXT NOT NULL CHECK(length(trim(target_net_id))>0),
twincat_version TEXT CHECK(twincat_version IN ('2','3')),
route_auto_add INTEGER NOT NULL DEFAULT 0 CHECK(route_auto_add IN (0,1)),
notification_interval_ms INTEGER CHECK(notification_interval_ms>0),
notification_trigger TEXT CHECK(notification_trigger IN ('cyclic','on_change')),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);

-- inst_dev_ext_iec104
CREATE TABLE "inst_dev_ext_iec104" (device_id TEXT PRIMARY KEY,
k INTEGER NOT NULL DEFAULT 12 CHECK(k>0),
w INTEGER NOT NULL DEFAULT 8 CHECK(w>0),
t0_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t0_ms>0),
t1_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t1_ms>0),
t2_ms INTEGER NOT NULL DEFAULT 1000 CHECK(t2_ms>0),
t3_ms INTEGER NOT NULL DEFAULT 10000 CHECK(t3_ms>0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT,
CHECK(w<=k AND t2_ms<=t1_ms));

-- inst_dev_ext_modbus
CREATE TABLE "inst_dev_ext_modbus" (device_id TEXT PRIMARY KEY,
slave_id INTEGER CHECK(slave_id BETWEEN 0 AND 255),
word_order TEXT CHECK(word_order IN ('big_endian','little_endian')),
read_merge_max_gap INTEGER CHECK(read_merge_max_gap>=0),
read_plan_cache_size INTEGER CHECK(read_plan_cache_size>=0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);

-- inst_device
CREATE TABLE "inst_device"(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
model_id TEXT NOT NULL REFERENCES dev_model(id) ON DELETE RESTRICT,
farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
"group" TEXT NOT NULL,
protocol TEXT NOT NULL REFERENCES "meta_protocol"(protocol) ON DELETE RESTRICT,
ip TEXT NOT NULL CHECK(length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
FOREIGN KEY(farm_id,"group") REFERENCES dev_group(farm_id,"group") ON DELETE RESTRICT);

-- inst_sink
CREATE TABLE inst_sink(id TEXT PRIMARY KEY NOT NULL,
target_type TEXT NOT NULL CHECK(target_type IN('kafka','redis','gateway','modbus_tcp')),
hostname TEXT CHECK(hostname IS NULL OR length(trim(hostname))>0),
ip TEXT CHECK(ip IS NULL OR length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
CHECK(hostname IS NOT NULL OR ip IS NOT NULL));

-- inst_sink_ext_gateway
CREATE TABLE "inst_sink_ext_gateway" (sink_id TEXT PRIMARY KEY,
gateway_id TEXT NOT NULL,
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
lease_ms INTEGER CHECK(lease_ms>0),
max_batch_size INTEGER CHECK(max_batch_size>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_kafka
CREATE TABLE "inst_sink_ext_kafka" (sink_id TEXT PRIMARY KEY NOT NULL,
bootstrap_servers TEXT NOT NULL CHECK(json_valid(bootstrap_servers) AND json_type(bootstrap_servers)='array'),
topic TEXT NOT NULL,
acks TEXT CHECK(acks IN ('all','0','1')),
enable_idempotence INTEGER CHECK(enable_idempotence IN (0,1)),
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
key_field TEXT NOT NULL DEFAULT 'wind_farm_device' CHECK(key_field='wind_farm_device'),
business_duplicate_policy TEXT NOT NULL DEFAULT 'allow_at_least_once' CHECK(business_duplicate_policy IN ('allow_at_least_once','require_dedup')),
dedup_identity_fields TEXT NOT NULL DEFAULT '["wind_farm_id","device_id","data_level","sample_time"]' CHECK(json_valid(dedup_identity_fields) AND json_type(dedup_identity_fields)='array'),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_modbus
CREATE TABLE "inst_sink_ext_modbus" (sink_id TEXT PRIMARY KEY,
unit_id INTEGER NOT NULL CHECK(unit_id BETWEEN 1 AND 247),
register_start INTEGER NOT NULL CHECK(register_start BETWEEN 0 AND 65535),
value_encoding TEXT NOT NULL,
quality_register_start INTEGER CHECK(quality_register_start BETWEEN 0 AND 65535),
quality_encoding TEXT NOT NULL DEFAULT 'separate_register' CHECK(quality_encoding='separate_register'),
quality_codes TEXT NOT NULL DEFAULT '{"good":0,"bad":1,"uncertain":2}' CHECK(json_valid(quality_codes) AND json_type(quality_codes)='object'),
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms BETWEEN 1 AND 30000),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_redis
CREATE TABLE "inst_sink_ext_redis" (sink_id TEXT PRIMARY KEY,
db_index INTEGER NOT NULL DEFAULT 0 CHECK(db_index>=0),
key_prefix TEXT,
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);


-- meta_datatype
CREATE TABLE "meta_datatype"(dtype TEXT PRIMARY KEY NOT NULL,
category TEXT NOT NULL,
bit_width INTEGER,
description TEXT NOT NULL) STRICT;

-- meta_db_version
CREATE TABLE "meta_db_version" (
            version TEXT PRIMARY KEY NOT NULL CHECK(version='2.3.0')) STRICT;

-- meta_iec104_cot
CREATE TABLE "meta_iec104_cot"(code INTEGER PRIMARY KEY NOT NULL,
name TEXT NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;

-- meta_iec104_type
CREATE TABLE "meta_iec104_type"(name TEXT PRIMARY KEY NOT NULL,
code INTEGER NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;

-- meta_protocol
CREATE TABLE "meta_protocol"(protocol TEXT PRIMARY KEY NOT NULL,
description TEXT NOT NULL) STRICT;

-- meta_protocol_datatype
CREATE TABLE "meta_protocol_datatype"(protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
size INTEGER NOT NULL CHECK(size>0),
description TEXT NOT NULL,
PRIMARY KEY(protocol,raw_dtype),
FOREIGN KEY(protocol) REFERENCES "meta_protocol"(protocol)) STRICT;

-- meta_quantity
CREATE TABLE "meta_quantity"(name TEXT PRIMARY KEY NOT NULL,
base_unit TEXT NOT NULL,
FOREIGN KEY(base_unit) REFERENCES "meta_unit"(unit) DEFERRABLE INITIALLY DEFERRED) STRICT;

-- meta_unit
CREATE TABLE "meta_unit"(unit TEXT PRIMARY KEY NOT NULL,
symbol TEXT NOT NULL,
quantity TEXT NOT NULL REFERENCES "meta_quantity"(name),
scale_to_base REAL NOT NULL,
offset_to_base REAL NOT NULL) STRICT;


-- dev_farm
CREATE TABLE "dev_farm"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)));

-- dev_group
CREATE TABLE "dev_group" ("group" TEXT NOT NULL CHECK(length(trim("group"))>0),
description TEXT, farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT, PRIMARY KEY(farm_id,"group"));

-- dev_model
CREATE TABLE dev_model(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
device_type TEXT NOT NULL,
point_table_name TEXT NOT NULL,
description TEXT,
FOREIGN KEY(point_table_name) REFERENCES pt_table(name) ON DELETE RESTRICT);


-- pt_business_point
CREATE TABLE pt_business_point(name TEXT PRIMARY KEY NOT NULL,
dtype TEXT NOT NULL REFERENCES "meta_datatype"(dtype),
unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
description TEXT) STRICT;

-- pt_group
CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL,
description TEXT);

-- pt_member
CREATE TABLE "pt_member"(table_name TEXT NOT NULL,
point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
PRIMARY KEY(table_name,point_name,point_set_id),
FOREIGN KEY(table_name) REFERENCES pt_table(name),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point
CREATE TABLE "pt_point"(name TEXT NOT NULL,
set_id TEXT NOT NULL REFERENCES "pt_set"(id) ON DELETE RESTRICT,
protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
business_point_name TEXT NOT NULL REFERENCES pt_business_point(name),
raw_unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
scale REAL NOT NULL,
offset REAL NOT NULL,
description TEXT,
PRIMARY KEY(name,set_id),
FOREIGN KEY(protocol,raw_dtype) REFERENCES "meta_protocol_datatype"(protocol,raw_dtype)) STRICT;

-- pt_point_ext_ads
CREATE TABLE "pt_point_ext_ads" (point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
symbol TEXT NOT NULL CHECK(length(trim(symbol)) > 0),
index_group INTEGER CHECK(index_group BETWEEN 0 AND 4294967295),
index_offset INTEGER CHECK(index_offset BETWEEN 0 AND 4294967295),
PRIMARY KEY(point_name, point_set_id),
FOREIGN KEY(point_name, point_set_id) REFERENCES pt_point(name, set_id),
CHECK ((index_group IS NULL) = (index_offset IS NULL))) STRICT;

-- pt_point_ext_iec104
CREATE TABLE "pt_point_ext_iec104"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
ca INTEGER NOT NULL CHECK(ca BETWEEN 0 AND 65535),
ioa INTEGER NOT NULL CHECK(ioa BETWEEN 0 AND 16777215),
type TEXT NOT NULL REFERENCES "meta_iec104_type"(name),
command_mode TEXT,
confirmation TEXT,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point_ext_modbus
CREATE TABLE "pt_point_ext_modbus"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
register_type TEXT NOT NULL,
address INTEGER NOT NULL,
count INTEGER NOT NULL CHECK(count>0),
slave_id INTEGER NOT NULL,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point_group
CREATE TABLE pt_point_group(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
"group" TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
PRIMARY KEY(point_name,point_set_id,"group"),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id) ON DELETE RESTRICT) STRICT;

-- pt_set
CREATE TABLE "pt_set"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT) STRICT;

-- pt_table
CREATE TABLE pt_table(name TEXT PRIMARY KEY NOT NULL,
protocol TEXT NOT NULL REFERENCES meta_protocol(protocol),
description TEXT) STRICT;


-- serv_collector
CREATE TABLE serv_collector("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
broker_id TEXT NOT NULL REFERENCES inst_broker(id) ON DELETE RESTRICT,
"delivery_mode" TEXT NOT NULL CHECK(delivery_mode IN ('realtime','reliable')),
"max_staleness_ms" INTEGER CHECK(max_staleness_ms>0),
"max_samples_per_batch" INTEGER NOT NULL CHECK(max_samples_per_batch>0),
"max_batch_bytes" INTEGER NOT NULL CHECK(max_batch_bytes>0),
"queue_capacity" INTEGER NOT NULL CHECK(queue_capacity>0),
"enqueue_timeout_s" REAL NOT NULL CHECK(enqueue_timeout_s>0),
"shutdown_timeout_s" REAL NOT NULL CHECK(shutdown_timeout_s>0),
"connect_timeout_s" REAL NOT NULL CHECK(connect_timeout_s>0),
"read_timeout_s" REAL NOT NULL CHECK(read_timeout_s>0),
"max_workers" INTEGER NOT NULL CHECK(max_workers>0),
"watchdog_interval_s" REAL NOT NULL CHECK(watchdog_interval_s>0),
"health_timeout_s" REAL NOT NULL CHECK(health_timeout_s>0),
"metrics_enabled" INTEGER NOT NULL DEFAULT 1 CHECK(metrics_enabled IN (0,1)),
"metrics_windows_s" TEXT NOT NULL CHECK(CASE WHEN json_valid(metrics_windows_s) THEN json_type(metrics_windows_s)='array' AND json_array_length(metrics_windows_s)>0 ELSE 0 END),
"metrics_publish_interval_s" INTEGER NOT NULL CHECK(metrics_publish_interval_s>0),
"metrics_max_staleness_s" INTEGER NOT NULL CHECK(metrics_max_staleness_s>0),
"metrics_event_capacity" INTEGER NOT NULL CHECK(metrics_event_capacity>0),
"metrics_pending_capacity" INTEGER NOT NULL CHECK(metrics_pending_capacity>0),
CHECK((delivery_mode='realtime' AND max_staleness_ms IS NOT NULL) OR (delivery_mode='reliable' AND max_staleness_ms IS NULL))) STRICT;

-- serv_commander
CREATE TABLE serv_commander("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"max_concurrency" INTEGER NOT NULL CHECK(max_concurrency>0),
"max_pending_per_device" INTEGER NOT NULL CHECK(max_pending_per_device>0),
"max_pending_global" INTEGER NOT NULL CHECK(max_pending_global>0),
"max_batch_size" INTEGER NOT NULL CHECK(max_batch_size>0),
"max_request_id_bytes" INTEGER NOT NULL CHECK(max_request_id_bytes>0),
"sqlite_path" TEXT NOT NULL CHECK(sqlite_path IS NULL OR length(trim(sqlite_path))>0),
"max_storage_bytes" INTEGER NOT NULL CHECK(max_storage_bytes>0),
"reserved_storage_bytes" INTEGER NOT NULL CHECK(reserved_storage_bytes>=0),
"retention_seconds" INTEGER NOT NULL CHECK(retention_seconds>0),
"cleanup_interval_seconds" INTEGER NOT NULL CHECK(cleanup_interval_seconds>0),
"storage_warning_ratio" REAL NOT NULL CHECK(storage_warning_ratio>0),
"admission_stop_ratio" REAL NOT NULL CHECK(admission_stop_ratio>0),
"accept_commit_timeout_ms" INTEGER NOT NULL CHECK(accept_commit_timeout_ms>0),
"persistence_interval_ms" INTEGER NOT NULL CHECK(persistence_interval_ms>0),
"persistence_batch_size" INTEGER NOT NULL CHECK(persistence_batch_size>0),
"persistence_max_events" INTEGER NOT NULL CHECK(persistence_max_events>0),
"audit_nats_servers" TEXT NOT NULL CHECK(CASE WHEN json_valid(audit_nats_servers) THEN json_type(audit_nats_servers)='array' AND json_array_length(audit_nats_servers)>0 ELSE 0 END),
"audit_stream" TEXT NOT NULL CHECK(audit_stream IS NULL OR length(trim(audit_stream))>0),
"audit_subject" TEXT NOT NULL CHECK(audit_subject IS NULL OR length(trim(audit_subject))>0),
"audit_retry_base_ms" INTEGER NOT NULL CHECK(audit_retry_base_ms>0),
"audit_retry_max_ms" INTEGER NOT NULL CHECK(audit_retry_max_ms>0),
"queue_default_ms" INTEGER NOT NULL CHECK(queue_default_ms>0),
"write_default_ms" INTEGER NOT NULL CHECK(write_default_ms>0),
"connect_ms" INTEGER NOT NULL CHECK(connect_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
CHECK(max_pending_global>=max_pending_per_device),
CHECK(reserved_storage_bytes<max_storage_bytes),
CHECK(storage_warning_ratio<admission_stop_ratio AND admission_stop_ratio<=1),
CHECK(audit_retry_max_ms>=audit_retry_base_ms)) STRICT;

-- serv_configuration
CREATE TABLE serv_configuration("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"sqlite_path" TEXT NOT NULL CHECK(sqlite_path IS NULL OR length(trim(sqlite_path))>0),
"backup_root" TEXT NOT NULL CHECK(backup_root IS NULL OR length(trim(backup_root))>0),
"max_request_bytes" INTEGER NOT NULL CHECK(max_request_bytes>0),
"write_timeout_ms" INTEGER NOT NULL CHECK(write_timeout_ms>0),
"max_backup_jobs" INTEGER NOT NULL CHECK(max_backup_jobs>0),
"max_concurrent_queries" INTEGER NOT NULL CHECK(max_concurrent_queries>0),
"page_size" INTEGER NOT NULL CHECK(page_size>0),
"max_workers" INTEGER NOT NULL CHECK(max_workers>0),
CHECK(page_size BETWEEN 1 AND 1000),
CHECK(max_workers BETWEEN 1 AND 256),
CHECK(max_request_bytes BETWEEN 1024 AND 67108864),
CHECK(write_timeout_ms<=120000),
CHECK(max_backup_jobs<=64),
CHECK(max_concurrent_queries<=1024)) STRICT;

-- serv_data_generator
CREATE TABLE serv_data_generator("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"output_max_inflight" INTEGER NOT NULL CHECK(output_max_inflight>0),
"output_grpc_timeout_s" REAL NOT NULL CHECK(output_grpc_timeout_s>0),
"buffer_max_batches" INTEGER NOT NULL CHECK(buffer_max_batches>0),
"max_points_per_batch" INTEGER NOT NULL CHECK(max_points_per_batch>0),
"replay_read_batch_size" INTEGER NOT NULL CHECK(replay_read_batch_size>0),
"diagnose_max_concurrent" INTEGER NOT NULL CHECK(diagnose_max_concurrent>0),
"diagnose_timeout_s" REAL NOT NULL CHECK(diagnose_timeout_s>0),
"diagnose_permit_wait_s" REAL NOT NULL CHECK(diagnose_permit_wait_s>0),
"recording_enabled" INTEGER NOT NULL DEFAULT 0 CHECK(recording_enabled IN (0,1)),
"recording_directory" TEXT NOT NULL CHECK(recording_directory IS NULL OR length(trim(recording_directory))>0),
"metrics_enabled" INTEGER NOT NULL DEFAULT 1 CHECK(metrics_enabled IN (0,1)),
"metrics_sample_s" REAL NOT NULL CHECK(metrics_sample_s>0),
"metrics_window_s" INTEGER NOT NULL CHECK(metrics_window_s>0),
"metrics_retain_s" INTEGER NOT NULL CHECK(metrics_retain_s>0),
"metrics_max_series" INTEGER NOT NULL CHECK(metrics_max_series>0),
CHECK(metrics_retain_s>=metrics_window_s)) STRICT;

-- serv_gateway
CREATE TABLE serv_gateway("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"request_max_bytes" INTEGER NOT NULL CHECK(request_max_bytes>0),
"metrics_window_seconds" INTEGER NOT NULL CHECK(metrics_window_seconds>0),
"metrics_collect_interval_ms" INTEGER NOT NULL CHECK(metrics_collect_interval_ms>0)) STRICT;

-- serv_sink
CREATE TABLE serv_sink("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"max_request_bytes" INTEGER NOT NULL CHECK(max_request_bytes>0),
"default_deadline_ms" INTEGER NOT NULL CHECK(default_deadline_ms>0),
broker_id TEXT NOT NULL REFERENCES inst_broker(id) ON DELETE RESTRICT,
"realtime_subject" TEXT NOT NULL CHECK(realtime_subject IN ('wh.rt.batch')),
"reliable_subject" TEXT NOT NULL CHECK(reliable_subject IN ('wh.hist.batch')),
"reliable_stream" TEXT NOT NULL CHECK(reliable_stream IS NULL OR length(trim(reliable_stream))>0),
"max_samples_per_batch" INTEGER NOT NULL CHECK(max_samples_per_batch>0),
"max_batch_bytes" INTEGER NOT NULL CHECK(max_batch_bytes>0),
"dead_letter_stream" TEXT NOT NULL CHECK(dead_letter_stream IS NULL OR length(trim(dead_letter_stream))>0),
"dead_letter_subject" TEXT NOT NULL CHECK(dead_letter_subject IS NULL OR length(trim(dead_letter_subject))>0),
"history_storage" TEXT NOT NULL CHECK(history_storage IN ('file','memory')),
"dlq_storage" TEXT NOT NULL CHECK(dlq_storage IN ('file','memory')),
"history_discard" TEXT NOT NULL CHECK(history_discard IN ('new')),
"dlq_discard" TEXT NOT NULL CHECK(dlq_discard IN ('new')),
"dlq_max_bytes" INTEGER NOT NULL CHECK(dlq_max_bytes>0),
"dlq_max_age_seconds" INTEGER NOT NULL CHECK(dlq_max_age_seconds>0),
"connect_timeout_ms" INTEGER NOT NULL CHECK(connect_timeout_ms>0),
"max_reconnect_interval_ms" INTEGER NOT NULL CHECK(max_reconnect_interval_ms>0),
"max_inflight_global" INTEGER NOT NULL CHECK(max_inflight_global>0),
"max_inflight_per_sink" INTEGER NOT NULL CHECK(max_inflight_per_sink>0),
"max_pending_points" INTEGER NOT NULL CHECK(max_pending_points>0),
"io_wait_timeout_ms" INTEGER NOT NULL CHECK(io_wait_timeout_ms>0),
"max_event_records" INTEGER NOT NULL CHECK(max_event_records>0),
"watchdog_interval_ms" INTEGER NOT NULL CHECK(watchdog_interval_ms>0),
"max_deliver" INTEGER NOT NULL CHECK(max_deliver=-1),
"ack_wait_seconds" INTEGER NOT NULL CHECK(ack_wait_seconds>0),
"retry_base_ms" INTEGER NOT NULL CHECK(retry_base_ms>0),
"retry_max_ms" INTEGER NOT NULL CHECK(retry_max_ms>0),
"max_inflight_per_delivery" INTEGER NOT NULL CHECK(max_inflight_per_delivery=1),
"transient_retry_policy" TEXT NOT NULL CHECK(transient_retry_policy IN ('continuous')),
"permanent_error_action" TEXT NOT NULL CHECK(permanent_error_action IN ('dlq')),
"replay_max_inflight" INTEGER NOT NULL CHECK(replay_max_inflight=1),
"replay_max_rate_per_second" INTEGER NOT NULL CHECK(replay_max_rate_per_second>0),
"replay_starvation_alarm_seconds" INTEGER NOT NULL CHECK(replay_starvation_alarm_seconds>0),
"dedup_key" TEXT NOT NULL CHECK(dedup_key IN ('batch_id')),
"metrics_compute_interval_ms" INTEGER NOT NULL CHECK(metrics_compute_interval_ms>0),
"metrics_window_ms" INTEGER NOT NULL CHECK(metrics_window_ms>0),
"supported_window_ms" TEXT NOT NULL CHECK(CASE WHEN json_valid(supported_window_ms) THEN json_type(supported_window_ms)='array' AND json_array_length(supported_window_ms)>0 ELSE 0 END),
"max_time_buckets" INTEGER NOT NULL CHECK(max_time_buckets>0),
"overrun_policy" TEXT NOT NULL CHECK(overrun_policy IN ('skip')),
"config_apply_timeout_ms" INTEGER NOT NULL CHECK(config_apply_timeout_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
"pull_max_messages" INTEGER NOT NULL DEFAULT 1024 CHECK(pull_max_messages BETWEEN 1 AND 4096),
"pull_max_bytes" INTEGER NOT NULL DEFAULT 16777216 CHECK(pull_max_bytes BETWEEN 1024 AND 67108864),
"pull_max_wait_ms" INTEGER NOT NULL DEFAULT 100 CHECK(pull_max_wait_ms BETWEEN 1 AND 1000),
CHECK(max_inflight_per_sink<=max_inflight_global),
CHECK(retry_max_ms>=retry_base_ms),
CHECK(watchdog_interval_ms BETWEEN 500 AND 60000),
CHECK(max_event_records<=10000),
CHECK(max_samples_per_batch<=10000),
CHECK(max_batch_bytes<=16777216)) STRICT;

-- serv_storage
CREATE TABLE "serv_storage"("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"kafka_sink_id" TEXT NOT NULL REFERENCES inst_sink_ext_kafka("sink_id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"kafka_group_id" TEXT NOT NULL CHECK(kafka_group_id IS NULL OR length(trim(kafka_group_id))>0),
"max_poll_records" INTEGER NOT NULL CHECK(max_poll_records>0),
"max_partition_workers" INTEGER NOT NULL CHECK(max_partition_workers>0),
"commit_interval_ms" INTEGER NOT NULL CHECK(commit_interval_ms>0),
"tdengine_hostname" TEXT CHECK(tdengine_hostname IS NULL OR length(trim(tdengine_hostname))>0),
"tdengine_ip" TEXT CHECK(tdengine_ip IS NULL OR length(trim(tdengine_ip))>0),
"tdengine_port" INTEGER NOT NULL CHECK(tdengine_port BETWEEN 1 AND 65535),
"db_precision" TEXT NOT NULL CHECK(db_precision IN ('ms','us','ns')),
"db_duration_days" INTEGER NOT NULL CHECK(db_duration_days>0),
"db_keep_days" INTEGER NOT NULL CHECK(db_keep_days>0),
"db_vgroups" INTEGER NOT NULL CHECK(db_vgroups>0),
"db_buffer_mb" INTEGER NOT NULL CHECK(db_buffer_mb>0),
"db_replica" INTEGER NOT NULL CHECK(db_replica>0),
"db_comp" INTEGER NOT NULL CHECK(db_comp IN (0,1,2)),
"db_cachemodel" TEXT NOT NULL CHECK(db_cachemodel IN ('none','last_row','last_value','both')),
"db_wal_level" INTEGER NOT NULL CHECK(db_wal_level IN (1,2)),
"db_wal_fsync_period_ms" INTEGER NOT NULL CHECK(db_wal_fsync_period_ms>=0),
"max_connections" INTEGER NOT NULL CHECK(max_connections>0),
"max_inflight_sql" INTEGER NOT NULL CHECK(max_inflight_sql>0),
"max_concurrent_ddl" INTEGER NOT NULL CHECK(max_concurrent_ddl>0),
"batch_max_rows" INTEGER NOT NULL CHECK(batch_max_rows>0),
"batch_max_bytes" INTEGER NOT NULL CHECK(batch_max_bytes>0),
"batch_wait_ms" INTEGER NOT NULL CHECK(batch_wait_ms>0),
"buffer_max_rows" INTEGER NOT NULL CHECK(buffer_max_rows>0),
"buffer_max_bytes" INTEGER NOT NULL CHECK(buffer_max_bytes>0),
"writer_count" INTEGER NOT NULL CHECK(writer_count>0),
"write_timeout_ms" INTEGER NOT NULL CHECK(write_timeout_ms>0),
"type_mapping" TEXT NOT NULL CHECK(CASE WHEN json_valid(type_mapping) THEN json_type(type_mapping)='object' ELSE 0 END),
"reconcile_interval_s" INTEGER NOT NULL CHECK(reconcile_interval_s>0),
"cache_max_bytes" INTEGER NOT NULL CHECK(cache_max_bytes>0),
"cache_directory" TEXT NOT NULL CHECK(cache_directory IS NULL OR length(trim(cache_directory))>0),
"query_max_page_size" INTEGER NOT NULL CHECK(query_max_page_size>0),
"query_max_range_days" INTEGER NOT NULL CHECK(query_max_range_days>0),
"query_max_concurrent" INTEGER NOT NULL CHECK(query_max_concurrent>0),
"query_timeout_ms" INTEGER NOT NULL CHECK(query_timeout_ms>0),
"export_root" TEXT NOT NULL CHECK(export_root IS NULL OR length(trim(export_root))>0),
"export_max_jobs" INTEGER NOT NULL CHECK(export_max_jobs>0),
"export_max_bytes" INTEGER NOT NULL CHECK(export_max_bytes>0),
"backup_enabled" INTEGER NOT NULL DEFAULT 0 CHECK(backup_enabled IN (0,1)),
"backup_root" TEXT NOT NULL CHECK(backup_root IS NULL OR length(trim(backup_root))>0),
"backup_max_jobs" INTEGER NOT NULL CHECK(backup_max_jobs>0),
"backup_max_bytes" INTEGER NOT NULL CHECK(backup_max_bytes>0),
"backup_timeout_s" INTEGER NOT NULL CHECK(backup_timeout_s>0),
"retry_initial_ms" INTEGER NOT NULL CHECK(retry_initial_ms>0),
"retry_max_ms" INTEGER NOT NULL CHECK(retry_max_ms>0),
"retry_max_attempts" INTEGER NOT NULL CHECK(retry_max_attempts>=0),
"auto_alter" INTEGER NOT NULL DEFAULT 0 CHECK(auto_alter IN (0,1)),
"allow_retention_shrink" INTEGER NOT NULL DEFAULT 0 CHECK(allow_retention_shrink IN (0,1)),
CHECK(tdengine_hostname IS NOT NULL OR tdengine_ip IS NOT NULL),
CHECK(db_keep_days>=db_duration_days),
CHECK(batch_max_rows<=buffer_max_rows),
CHECK(batch_max_bytes<=buffer_max_bytes),
CHECK(writer_count<=max_connections),
CHECK(retry_max_ms>=retry_initial_ms)) STRICT;

-- serv_storage_farm
CREATE TABLE serv_storage_farm (
            storage_id TEXT NOT NULL REFERENCES serv_storage(id) ON DELETE RESTRICT,
            farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
            PRIMARY KEY(storage_id,farm_id)) STRICT;


CREATE TABLE serv_energy_manager (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 configuration_id TEXT NOT NULL REFERENCES serv_configuration(id) ON DELETE RESTRICT,
 farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 bind_host TEXT NOT NULL CHECK(length(trim(bind_host))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 redis_endpoint TEXT NOT NULL CHECK(length(trim(redis_endpoint))>0),
 commander_endpoint TEXT NOT NULL CHECK(length(trim(commander_endpoint))>0),
 t_config_rpc_s REAL NOT NULL CHECK(t_config_rpc_s>0),
 t_send_s REAL NOT NULL CHECK(t_send_s>0),
 t_rpc_s REAL NOT NULL CHECK(t_rpc_s>0),
 t_query_s REAL NOT NULL CHECK(t_query_s>0),
 t_state_s REAL NOT NULL CHECK(t_state_s>0),
 batch_size INTEGER NOT NULL CHECK(batch_size>0),
 stream_buffer_size INTEGER NOT NULL CHECK(stream_buffer_size>0),
 max_subscriptions INTEGER NOT NULL CHECK(max_subscriptions>0),
 startup_control_policy BLOB NOT NULL
) STRICT;

CREATE TABLE serv_energy_manager_mode (
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 control_mode TEXT NOT NULL CHECK(control_mode IN ('AGC','AVC','PFR','INR','PVR')),
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,control_mode)
) STRICT;

CREATE TABLE serv_energy_manager_policy (
 service_id TEXT NOT NULL,
 control_mode TEXT NOT NULL,
 channel TEXT NOT NULL CHECK(channel IN ('P','Q')),
 direction TEXT NOT NULL CHECK(direction IN ('UP','DOWN')),
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,control_mode,channel,direction),
 FOREIGN KEY(service_id,control_mode) REFERENCES serv_energy_manager_mode(service_id,control_mode) ON DELETE CASCADE
) STRICT;

CREATE TABLE serv_energy_manager_device (
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,device_id)
) STRICT;

CREATE TABLE serv_energy_manager_point (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 scope TEXT NOT NULL CHECK(scope IN ('FARM','DEVICE')),
 device_id TEXT REFERENCES inst_device(id) ON DELETE RESTRICT,
 point_role TEXT NOT NULL CHECK(length(trim(point_role))>0),
 channel TEXT NOT NULL CHECK(channel IN ('P','Q','BOTH')),
 options BLOB NOT NULL CHECK(length(options)>0),
 CHECK((scope='FARM' AND device_id IS NULL) OR (scope='DEVICE' AND device_id IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX ux_energy_manager_point_scope_role
 ON serv_energy_manager_point(service_id,scope,COALESCE(device_id,''),point_role,channel);

-- task_collector
CREATE TABLE "task_collector" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
 interval_ms INTEGER NOT NULL CHECK(interval_ms>0),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(collector_id,device_group,point_group)
) STRICT;

-- task_commander
CREATE TABLE "task_commander" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 commander_id TEXT NOT NULL REFERENCES serv_commander(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 gateway_task_id TEXT NOT NULL REFERENCES task_gateway(id) ON DELETE RESTRICT,
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(commander_id,device_id)
 ) STRICT;

-- task_data_generator
CREATE TABLE "task_data_generator" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 generator_id TEXT NOT NULL REFERENCES serv_data_generator(id) ON DELETE RESTRICT,
 scenario TEXT NOT NULL CHECK(json_valid(scenario) AND json_type(scenario)='object'),
 model_parameters TEXT NOT NULL CHECK(json_valid(model_parameters) AND json_type(model_parameters)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(generator_id,scenario)
 ) STRICT;

-- task_delivery
CREATE TABLE "task_delivery" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 sink_service_id TEXT NOT NULL REFERENCES serv_sink(id) ON DELETE RESTRICT,
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT REFERENCES pt_group("group") ON DELETE RESTRICT,
 sink_id TEXT NOT NULL REFERENCES inst_sink(id) ON DELETE RESTRICT,
 data_level TEXT NOT NULL CHECK(data_level IN ('raw','protocol','business')),
 delivery_mode TEXT NOT NULL CHECK(delivery_mode IN ('realtime','reliable')),
 policy TEXT CHECK(policy IN('periodic','on_change','change_with_heartbeat')),
 period_ms INTEGER CHECK(period_ms>0),
 absolute_threshold REAL CHECK(absolute_threshold>=0),
 relative_threshold REAL CHECK(relative_threshold>=0),
 max_age_ms INTEGER CHECK(max_age_ms>0),
 retry_base_ms INTEGER CHECK(retry_base_ms>0),
 retry_max_ms INTEGER CHECK(retry_max_ms>=retry_base_ms),
 dead_letter_subject TEXT,
 target_mappings TEXT CHECK(target_mappings IS NULL OR (json_valid(target_mappings) AND json_type(target_mappings)='array')),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 CHECK(enabled=0 OR (point_group IS NOT NULL AND point_group!='unclassified')),
 CHECK((delivery_mode='realtime' AND policy IS NOT NULL AND period_ms IS NOT NULL) OR (delivery_mode='reliable' AND policy IS NULL AND period_ms IS NULL)),
 CHECK((delivery_mode='realtime' AND retry_base_ms IS NULL AND retry_max_ms IS NULL) OR delivery_mode='reliable')
) STRICT;

-- task_gateway
CREATE TABLE "task_gateway" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 gateway_id TEXT NOT NULL REFERENCES serv_gateway(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 listen_host TEXT NOT NULL CHECK(length(trim(listen_host))>0),
 listen_port INTEGER NOT NULL CHECK(listen_port BETWEEN 1 AND 65535),
 control TEXT NOT NULL CHECK(json_valid(control) AND json_type(control)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(gateway_id,device_id), UNIQUE(gateway_id,listen_host,listen_port)
 ) STRICT;


CREATE TABLE serv_energy_evaluator (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 configuration_id TEXT NOT NULL REFERENCES serv_configuration(id),
 farm_id TEXT NOT NULL UNIQUE REFERENCES dev_farm(id),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 bind_host TEXT NOT NULL CHECK(length(trim(bind_host))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;
CREATE TABLE serv_evaluation_basis (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 farm_id TEXT NOT NULL REFERENCES dev_farm(id),
 document_key TEXT NOT NULL CHECK(length(trim(document_key))>0),
 version TEXT NOT NULL CHECK(length(trim(version))>0),
 effective_from_ms INTEGER NOT NULL,
 effective_to_ms INTEGER CHECK(effective_to_ms>effective_from_ms),
 options BLOB NOT NULL CHECK(length(options)>0),
 UNIQUE(farm_id,document_key,version)
) STRICT;
CREATE TABLE serv_evaluation_rule (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 basis_id TEXT NOT NULL REFERENCES serv_evaluation_basis(id),
 clause_id TEXT NOT NULL CHECK(length(trim(clause_id))>0),
 algorithm_id TEXT NOT NULL CHECK(length(trim(algorithm_id))>0),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;
CREATE TABLE task_evaluation (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_evaluator(id),
 rule_id TEXT NOT NULL REFERENCES serv_evaluation_rule(id),
 kafka_delivery_id TEXT NOT NULL REFERENCES task_delivery(id),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 start_on_boot INTEGER NOT NULL DEFAULT 0 CHECK(start_on_boot IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0),
 CHECK(start_on_boot<=enabled)
) STRICT;
CREATE TABLE serv_energy_trial (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;

CREATE TABLE inst_server (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(id) BETWEEN 1 AND 63),
 address TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(address)) BETWEEN 1 AND 253),
 managed INTEGER NOT NULL DEFAULT 0 CHECK(managed IN (0,1)),
 UNIQUE(id, managed)
) STRICT;
CREATE TABLE inst_server_farm (
 server_id TEXT NOT NULL REFERENCES inst_server(id) ON DELETE RESTRICT,
 farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
 PRIMARY KEY(server_id, farm_id)
) STRICT;
CREATE TABLE inst_infrastructure (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(id) BETWEEN 1 AND 63),
 server_id TEXT NOT NULL REFERENCES inst_server(id) ON DELETE RESTRICT,
 kind TEXT NOT NULL CHECK(kind IN ('nats','kafka','redis','tdengine')),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 managed INTEGER NOT NULL DEFAULT 0 CHECK(managed IN (0,1)),
 alias TEXT CHECK(alias IS NULL OR (managed=1 AND length(trim(alias)) BETWEEN 1 AND 253)),
 requires_control INTEGER GENERATED ALWAYS AS (CASE WHEN managed=1 THEN 1 END) VIRTUAL,
 FOREIGN KEY(server_id,requires_control) REFERENCES inst_server(id,managed),
 UNIQUE(server_id,port)
) STRICT;
CREATE TABLE inst_dependency (
 infrastructure_id TEXT NOT NULL REFERENCES inst_infrastructure(id) ON DELETE RESTRICT,
 broker_id TEXT UNIQUE REFERENCES inst_broker(id) ON DELETE CASCADE,
 sink_id TEXT UNIQUE REFERENCES inst_sink(id) ON DELETE CASCADE,
 storage_id TEXT UNIQUE REFERENCES serv_storage(id) ON DELETE CASCADE,
 commander_id TEXT UNIQUE REFERENCES serv_commander(id) ON DELETE CASCADE,
 CHECK((broker_id IS NOT NULL)+(sink_id IS NOT NULL)+(storage_id IS NOT NULL)+(commander_id IS NOT NULL)=1)
) STRICT;
CREATE VIEW infrastructure_endpoint AS
 SELECT i.id,i.kind,COALESCE(i.alias,s.address) AS host,i.port
 FROM inst_infrastructure i JOIN inst_server s ON s.id=i.server_id;
CREATE TRIGGER dependency_connect AFTER INSERT ON inst_dependency BEGIN
 SELECT CASE WHEN (SELECT kind FROM inst_infrastructure WHERE id=NEW.infrastructure_id)
  IS NOT (CASE WHEN NEW.broker_id IS NOT NULL OR NEW.commander_id IS NOT NULL THEN 'nats'
   WHEN NEW.storage_id IS NOT NULL THEN 'tdengine'
   ELSE (SELECT target_type FROM inst_sink WHERE id=NEW.sink_id) END)
  THEN RAISE(ABORT,'incompatible infrastructure') END;
 UPDATE inst_broker SET (hostname,port)=(SELECT host,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.broker_id;
 UPDATE inst_sink SET (hostname,ip,port)=(SELECT host,NULL,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.sink_id;
 UPDATE inst_sink_ext_kafka SET bootstrap_servers=(SELECT json_array(host||':'||port) FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE sink_id=NEW.sink_id;
 UPDATE serv_storage SET (tdengine_hostname,tdengine_ip,tdengine_port)=(SELECT host,NULL,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.storage_id;
 UPDATE serv_commander SET audit_nats_servers=(SELECT json_array('nats://'||host||':'||port) FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.commander_id;
END;
CREATE TRIGGER dependency_rebind BEFORE UPDATE ON inst_dependency BEGIN
 SELECT RAISE(ABORT,'replace dependency binding');
END;
CREATE TRIGGER infrastructure_bound BEFORE UPDATE OF server_id,kind,port,alias ON inst_infrastructure
 WHEN EXISTS(SELECT 1 FROM inst_dependency WHERE infrastructure_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'infrastructure is bound'); END;
CREATE TRIGGER server_bound BEFORE UPDATE OF address ON inst_server
 WHEN EXISTS(SELECT 1 FROM inst_infrastructure WHERE server_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'server has infrastructure'); END;
CREATE VIEW infrastructure_conflict AS
 SELECT d.infrastructure_id FROM inst_dependency d
 LEFT JOIN infrastructure_endpoint e ON e.id=d.infrastructure_id
 LEFT JOIN inst_broker b ON b.id=d.broker_id
 LEFT JOIN inst_sink s ON s.id=d.sink_id
 LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=d.sink_id
 LEFT JOIN serv_storage t ON t.id=d.storage_id
 LEFT JOIN serv_commander c ON c.id=d.commander_id
 WHERE e.id IS NULL
 OR (d.broker_id IS NOT NULL AND (e.kind IS NOT 'nats' OR b.hostname IS NOT e.host OR b.port IS NOT e.port))
 OR (d.sink_id IS NOT NULL AND (s.target_type IS NOT e.kind OR s.hostname IS NOT e.host OR s.ip IS NOT NULL OR s.port IS NOT e.port
   OR (e.kind='kafka' AND json(k.bootstrap_servers) IS NOT json_array(e.host||':'||e.port))))
 OR (d.storage_id IS NOT NULL AND (e.kind IS NOT 'tdengine' OR t.tdengine_hostname IS NOT e.host OR t.tdengine_ip IS NOT NULL OR t.tdengine_port IS NOT e.port))
 OR (d.commander_id IS NOT NULL AND (e.kind IS NOT 'nats' OR json(c.audit_nats_servers) IS NOT json_array('nats://'||e.host||':'||e.port)));
CREATE TABLE serv_domain_policy(
 id TEXT PRIMARY KEY CHECK(length(trim(id))>0),
 farm_id TEXT NOT NULL REFERENCES dev_farm(id),
 scope TEXT NOT NULL CHECK(scope IN ('farm','model','device')),
 object_id TEXT NOT NULL CHECK(length(trim(object_id))>0),
 kind TEXT NOT NULL CHECK(kind IN ('alarm','state','parameter','curve','signal','quality','operation','recording','resource','binding')),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 revision INTEGER NOT NULL CHECK(revision BETWEEN 1 AND 4294967295),
 from_ms INTEGER NOT NULL, to_ms INTEGER CHECK(to_ms>from_ms),
 enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),
 payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 1048576),
 UNIQUE(farm_id,scope,object_id,kind,name,revision)
) STRICT;
CREATE INDEX policy_active ON serv_domain_policy(farm_id,kind,enabled,from_ms,to_ms);

-- dev_farm_view
CREATE VIEW dev_farm_view AS
            SELECT f.id AS farm_id, f.name AS farm_name, f.enabled,
            count(d.id) AS device_count,
            count(CASE WHEN d.enabled=1 THEN 1 END) AS enabled_device_count
            FROM dev_farm f LEFT JOIN inst_device d ON d.farm_id=f.id
            GROUP BY f.id;

-- inst_device_view
CREATE VIEW inst_device_view AS
            SELECT d.*, f.name AS farm_name,m.device_type,m.point_table_name
            FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id
            JOIN dev_model m ON m.id=d.model_id;

-- inst_sink_view
CREATE VIEW inst_sink_view AS SELECT s.id AS sink_id,s.target_type,s.hostname,s.ip,s.port,s.enabled,k.bootstrap_servers,k.topic,k.acks,k.enable_idempotence,k.write_timeout_ms AS kafka_write_timeout_ms,k.key_field,k.business_duplicate_policy,k.dedup_identity_fields,r.db_index,r.key_prefix,r.write_timeout_ms AS redis_write_timeout_ms,g.gateway_id,g.write_timeout_ms AS gateway_write_timeout_ms,g.lease_ms,g.max_batch_size,b.unit_id,b.register_start,b.value_encoding,b.quality_register_start,b.quality_encoding,b.quality_codes,b.write_timeout_ms AS modbus_write_timeout_ms,s.description FROM inst_sink s LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=s.id AND s.target_type='kafka' LEFT JOIN inst_sink_ext_redis r ON r.sink_id=s.id AND s.target_type='redis' LEFT JOIN inst_sink_ext_gateway g ON g.sink_id=s.id AND s.target_type='gateway' LEFT JOIN inst_sink_ext_modbus b ON b.sink_id=s.id AND s.target_type='modbus_tcp';

-- pt_table_view
CREATE VIEW pt_table_view AS
SELECT m.table_name AS table_name,p.name AS point_name,p.set_id AS point_set_id,p.protocol,p.raw_dtype,b.dtype,
 p.business_point_name,p.raw_unit,b.unit,u.symbol AS unit_symbol,
 p.scale,p.offset,p.description,(SELECT group_concat(g."group",',') FROM (SELECT "group" FROM pt_point_group WHERE point_name=p.name AND point_set_id=p.set_id ORDER BY "group") g) AS point_groups,dt.size AS raw_size,
 a.symbol,a.index_group,a.index_offset,
 mb.register_type,mb.address,mb.count,mb.slave_id,
 ie.ca,ie.ioa,ie.type AS type_name,it.code AS type_code,ie.command_mode,ie.confirmation
FROM pt_member m
JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
JOIN pt_business_point b ON b.name=p.business_point_name
JOIN meta_unit u ON u.unit=b.unit
JOIN meta_protocol_datatype dt ON dt.protocol=p.protocol AND dt.raw_dtype=p.raw_dtype
LEFT JOIN pt_point_ext_ads a ON a.point_name=p.name AND a.point_set_id=p.set_id
LEFT JOIN pt_point_ext_modbus mb ON mb.point_name=p.name AND mb.point_set_id=p.set_id
LEFT JOIN pt_point_ext_iec104 ie ON ie.point_name=p.name AND ie.point_set_id=p.set_id
LEFT JOIN meta_iec104_type it ON it.name=ie.type;

-- serv_collector_view
CREATE VIEW serv_collector_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_collector s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_commander_view
CREATE VIEW serv_commander_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_commander s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_configuration_view
CREATE VIEW serv_configuration_view AS SELECT s.* FROM serv_configuration s;

-- serv_data_generator_view
CREATE VIEW serv_data_generator_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_data_generator s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_gateway_view
CREATE VIEW serv_gateway_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_gateway s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_sink_view
CREATE VIEW serv_sink_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_sink s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_storage_farm_view
CREATE VIEW serv_storage_farm_view AS
            SELECT sf.storage_id,sf.farm_id,f.name AS farm_name,
            f.enabled AS farm_enabled, s.enabled AS storage_enabled,
            (f.enabled=1 AND s.enabled=1) AS accept_new_data
            FROM serv_storage_farm sf
            JOIN dev_farm f ON f.id=sf.farm_id
            JOIN serv_storage s ON s.id=sf.storage_id;

-- serv_storage_view
CREATE VIEW serv_storage_view AS SELECT s.* FROM serv_storage s;

-- task_collector_view
CREATE VIEW task_collector_view AS
            SELECT t.*,c.farm_id,f.name AS farm_name,f.enabled AS farm_enabled,
            c.enabled AS service_enabled,
            (f.enabled=1 AND c.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id
            JOIN dev_farm f ON f.id=c.farm_id;

-- task_commander_view
CREATE VIEW task_commander_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            g.gateway_id AS gateway_service_id
            FROM task_commander t JOIN serv_commander s ON s.id=t.commander_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN task_gateway g ON g.id=t.gateway_task_id;

-- task_data_generator_view
CREATE VIEW task_data_generator_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_data_generator t JOIN serv_data_generator s ON s.id=t.generator_id
            JOIN dev_farm f ON f.id=s.farm_id;

-- task_delivery_view
CREATE VIEW task_delivery_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,
            s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            k.target_type FROM task_delivery t
            JOIN serv_sink s ON s.id=t.sink_service_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_sink k ON k.id=t.sink_id;

-- task_gateway_view
CREATE VIEW task_gateway_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            d.protocol AS device_protocol FROM task_gateway t
            JOIN serv_gateway s ON s.id=t.gateway_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_device d ON d.id=t.device_id;

-- EnergyManager business Views
CREATE VIEW serv_energy_manager_view AS
 SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
 (s.enabled=1 AND f.enabled=1) AS effective_enabled
 FROM serv_energy_manager s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_energy_manager_mode_view AS SELECT m.*,s.farm_id
 FROM serv_energy_manager_mode m JOIN serv_energy_manager s ON s.id=m.service_id;
CREATE VIEW serv_energy_manager_policy_view AS SELECT p.*,s.farm_id
 FROM serv_energy_manager_policy p JOIN serv_energy_manager s ON s.id=p.service_id;
CREATE VIEW serv_energy_manager_device_view AS SELECT d.*,s.farm_id
 FROM serv_energy_manager_device d JOIN serv_energy_manager s ON s.id=d.service_id;
CREATE VIEW serv_energy_manager_point_view AS SELECT p.*,s.farm_id
 FROM serv_energy_manager_point p JOIN serv_energy_manager s ON s.id=p.service_id;
CREATE VIEW serv_energy_evaluator_view AS SELECT * FROM serv_energy_evaluator;
CREATE VIEW serv_evaluation_basis_view AS SELECT * FROM serv_evaluation_basis;
CREATE VIEW serv_evaluation_rule_view AS SELECT * FROM serv_evaluation_rule;
CREATE VIEW task_evaluation_view AS SELECT * FROM task_evaluation;
CREATE VIEW serv_domain_policy_view AS SELECT * FROM serv_domain_policy;
CREATE VIEW serv_energy_trial_view AS SELECT * FROM serv_energy_trial;


-- dev_model_update_guard
CREATE TRIGGER dev_model_update_guard BEFORE UPDATE OF point_table_name ON dev_model
 WHEN EXISTS(SELECT 1 FROM inst_device WHERE model_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'model referenced by device'); END;

-- inst_dev_ext_ads_insert_guard
CREATE TRIGGER inst_dev_ext_ads_insert_guard BEFORE INSERT ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_ads_update_guard
CREATE TRIGGER inst_dev_ext_ads_update_guard BEFORE UPDATE ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_iec104_insert_guard
CREATE TRIGGER inst_dev_ext_iec104_insert_guard BEFORE INSERT ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_iec104_update_guard
CREATE TRIGGER inst_dev_ext_iec104_update_guard BEFORE UPDATE ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_modbus_insert_guard
CREATE TRIGGER inst_dev_ext_modbus_insert_guard BEFORE INSERT ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_modbus_update_guard
CREATE TRIGGER inst_dev_ext_modbus_update_guard BEFORE UPDATE ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_device_scope_insert
CREATE TRIGGER inst_device_scope_insert
                BEFORE INSERT ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;

-- inst_device_scope_update
CREATE TRIGGER inst_device_scope_update
                BEFORE UPDATE ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;

-- inst_sink_ext_gateway_insert_guard
CREATE TRIGGER inst_sink_ext_gateway_insert_guard BEFORE INSERT ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_gateway_update_guard
CREATE TRIGGER inst_sink_ext_gateway_update_guard BEFORE UPDATE ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_kafka_insert_guard
CREATE TRIGGER inst_sink_ext_kafka_insert_guard BEFORE INSERT ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_kafka_update_guard
CREATE TRIGGER inst_sink_ext_kafka_update_guard BEFORE UPDATE ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_modbus_insert_guard
CREATE TRIGGER inst_sink_ext_modbus_insert_guard BEFORE INSERT ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_modbus_update_guard
CREATE TRIGGER inst_sink_ext_modbus_update_guard BEFORE UPDATE ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_redis_insert_guard
CREATE TRIGGER inst_sink_ext_redis_insert_guard BEFORE INSERT ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_redis_update_guard
CREATE TRIGGER inst_sink_ext_redis_update_guard BEFORE UPDATE ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_kind_guard
CREATE TRIGGER inst_sink_kind_guard BEFORE UPDATE OF target_type ON inst_sink
 WHEN NEW.target_type!=OLD.target_type
 BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM "inst_sink_ext_kafka" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_redis" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_gateway" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_modbus" WHERE sink_id=OLD.id)
 THEN RAISE(ABORT,'sink extension exists') END; END;

-- meta_protocol_dtype_guard
CREATE TRIGGER meta_protocol_dtype_guard BEFORE UPDATE ON "meta_protocol_datatype" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE protocol=OLD.protocol AND raw_dtype=OLD.raw_dtype) THEN RAISE(ABORT,'referenced protocol dtype') END;END;

-- meta_unit_update_guard
CREATE TRIGGER meta_unit_update_guard BEFORE UPDATE OF quantity,symbol,scale_to_base,offset_to_base,unit ON "meta_unit" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE raw_unit=OLD.unit) OR EXISTS(SELECT 1 FROM pt_business_point WHERE unit=OLD.unit) OR EXISTS(SELECT 1 FROM "meta_quantity" WHERE base_unit=OLD.unit) THEN RAISE(ABORT,'referenced Unit') END;END;

-- pt_business_point_update_guard
CREATE TRIGGER pt_business_point_update_guard BEFORE UPDATE OF dtype,unit,name ON pt_business_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE business_point_name=OLD.name) THEN RAISE(ABORT,'referenced BusinessPoint') END;END;

-- pt_member_ads_guard
CREATE TRIGGER pt_member_ads_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='ads' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_ads" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing ADS extension'); END;

-- pt_member_extension_update_guard
CREATE TRIGGER pt_member_extension_update_guard BEFORE UPDATE ON pt_member BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_point p WHERE p.name=NEW.point_name AND p.set_id=NEW.point_set_id AND ((p.protocol='ads' AND EXISTS(SELECT 1 FROM "pt_point_ext_ads" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='modbus' AND EXISTS(SELECT 1 FROM "pt_point_ext_modbus" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='iec104' AND EXISTS(SELECT 1 FROM "pt_point_ext_iec104" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)))) THEN RAISE(ABORT,'missing protocol extension') END; END;

-- pt_member_iec_guard
CREATE TRIGGER pt_member_iec_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='iec104' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_iec104" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing IEC104 extension'); END;

-- pt_member_insert_guard
CREATE TRIGGER pt_member_insert_guard BEFORE INSERT ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name) THEN RAISE(ABORT,'duplicate business point in table') END;
END;

-- pt_member_modbus_guard
CREATE TRIGGER pt_member_modbus_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='modbus' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_modbus" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing Modbus extension'); END;

-- pt_member_update_guard
CREATE TRIGGER pt_member_update_guard BEFORE UPDATE ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name AND m.rowid<>OLD.rowid) THEN RAISE(ABORT,'duplicate business point in table') END;
END;

-- pt_point_delete_guard
CREATE TRIGGER pt_point_delete_guard BEFORE DELETE ON pt_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member WHERE point_name=OLD.name AND point_set_id=OLD.set_id) THEN RAISE(ABORT,'referenced Point') END;END;

-- pt_point_ext_ads_guard
CREATE TRIGGER pt_point_ext_ads_guard BEFORE INSERT ON "pt_point_ext_ads" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong ADS protocol');END;

-- pt_point_ext_ads_protect_delete
CREATE TRIGGER pt_point_ext_ads_protect_delete BEFORE DELETE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_ads_protect_update
CREATE TRIGGER pt_point_ext_ads_protect_update BEFORE UPDATE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_ads_update_protocol_guard
CREATE TRIGGER pt_point_ext_ads_update_protocol_guard BEFORE UPDATE ON pt_point_ext_ads WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_ext_iec104_guard
CREATE TRIGGER pt_point_ext_iec104_guard BEFORE INSERT ON "pt_point_ext_iec104" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong IEC104 protocol');END;

-- pt_point_ext_iec104_protect_delete
CREATE TRIGGER pt_point_ext_iec104_protect_delete BEFORE DELETE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_iec104_protect_update
CREATE TRIGGER pt_point_ext_iec104_protect_update BEFORE UPDATE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_iec104_update_protocol_guard
CREATE TRIGGER pt_point_ext_iec104_update_protocol_guard BEFORE UPDATE ON pt_point_ext_iec104 WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_ext_modbus_guard
CREATE TRIGGER pt_point_ext_modbus_guard BEFORE INSERT ON "pt_point_ext_modbus" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong Modbus protocol');END;

-- pt_point_ext_modbus_protect_delete
CREATE TRIGGER pt_point_ext_modbus_protect_delete BEFORE DELETE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_modbus_protect_update
CREATE TRIGGER pt_point_ext_modbus_protect_update BEFORE UPDATE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_modbus_update_protocol_guard
CREATE TRIGGER pt_point_ext_modbus_update_protocol_guard BEFORE UPDATE ON pt_point_ext_modbus WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_update_guard
CREATE TRIGGER pt_point_update_guard BEFORE UPDATE OF name,set_id,protocol,raw_dtype,business_point_name,raw_unit,scale,offset,description ON pt_point BEGIN SELECT RAISE(ABORT,'Point immutable'); END;

-- pt_table_protocol_guard
CREATE TRIGGER pt_table_protocol_guard BEFORE UPDATE OF protocol ON pt_table WHEN NEW.protocol<>OLD.protocol AND (EXISTS(SELECT 1 FROM pt_member WHERE table_name=OLD.name) OR EXISTS(SELECT 1 FROM dev_model WHERE point_table_name=OLD.name)) BEGIN SELECT RAISE(ABORT,'referenced PointTable protocol'); END;

-- serv_commander_nats_urls_insert_guard
CREATE TRIGGER serv_commander_nats_urls_insert_guard BEFORE INSERT ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;

-- serv_commander_nats_urls_update_guard
CREATE TRIGGER serv_commander_nats_urls_update_guard BEFORE UPDATE ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;

-- serv_storage_type_mapping_insert_guard
CREATE TRIGGER serv_storage_type_mapping_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;

-- serv_storage_type_mapping_update_guard
CREATE TRIGGER serv_storage_type_mapping_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;

-- task_collector_scope_insert
CREATE TRIGGER task_collector_scope_insert
                BEFORE INSERT ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;

-- task_collector_scope_update
CREATE TRIGGER task_collector_scope_update
                BEFORE UPDATE ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;

-- task_commander_scope_insert
CREATE TRIGGER task_commander_scope_insert
                BEFORE INSERT ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;

-- task_commander_scope_update
CREATE TRIGGER task_commander_scope_update
                BEFORE UPDATE ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;

-- task_data_generator_scope_insert
CREATE TRIGGER task_data_generator_scope_insert
                BEFORE INSERT ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;

-- task_data_generator_scope_update
CREATE TRIGGER task_data_generator_scope_update
                BEFORE UPDATE ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;

-- task_delivery_scope_insert
CREATE TRIGGER task_delivery_scope_insert
                BEFORE INSERT ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;

-- task_delivery_scope_update
CREATE TRIGGER task_delivery_scope_update
                BEFORE UPDATE ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;

-- task_gateway_scope_insert
CREATE TRIGGER task_gateway_scope_insert
                BEFORE INSERT ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;

-- task_gateway_scope_update
CREATE TRIGGER task_gateway_scope_update
                BEFORE UPDATE ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;
