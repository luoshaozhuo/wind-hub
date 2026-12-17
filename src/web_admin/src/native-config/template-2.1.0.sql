CREATE TABLE dev_model(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
device_type TEXT NOT NULL,
point_table_name TEXT NOT NULL,
description TEXT,
FOREIGN KEY(point_table_name) REFERENCES pt_table(name) ON DELETE RESTRICT);
CREATE TABLE "inst_dev_ext_ads" (device_id TEXT PRIMARY KEY,
target_net_id TEXT NOT NULL CHECK(length(trim(target_net_id))>0),
twincat_version TEXT CHECK(twincat_version IN ('2','3')),
route_auto_add INTEGER NOT NULL DEFAULT 0 CHECK(route_auto_add IN (0,1)),
notification_interval_ms INTEGER CHECK(notification_interval_ms>0),
notification_trigger TEXT CHECK(notification_trigger IN ('cyclic','on_change')),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
CREATE TABLE "inst_dev_ext_iec104" (device_id TEXT PRIMARY KEY,
k INTEGER NOT NULL DEFAULT 12 CHECK(k>0),
w INTEGER NOT NULL DEFAULT 8 CHECK(w>0),
t0_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t0_ms>0),
t1_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t1_ms>0),
t2_ms INTEGER NOT NULL DEFAULT 1000 CHECK(t2_ms>0),
t3_ms INTEGER NOT NULL DEFAULT 10000 CHECK(t3_ms>0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT,
CHECK(w<=k AND t2_ms<=t1_ms));
CREATE TABLE "inst_dev_ext_modbus" (device_id TEXT PRIMARY KEY,
slave_id INTEGER CHECK(slave_id BETWEEN 0 AND 255),
word_order TEXT CHECK(word_order IN ('big_endian','little_endian')),
read_merge_max_gap INTEGER CHECK(read_merge_max_gap>=0),
read_plan_cache_size INTEGER CHECK(read_plan_cache_size>=0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
CREATE TABLE inst_sink(id TEXT PRIMARY KEY NOT NULL,
target_type TEXT NOT NULL CHECK(target_type IN('kafka','redis','gateway','modbus_tcp')),
hostname TEXT CHECK(hostname IS NULL OR length(trim(hostname))>0),
ip TEXT CHECK(ip IS NULL OR length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
CHECK(hostname IS NOT NULL OR ip IS NOT NULL));
CREATE TABLE "inst_sink_ext_gateway" (sink_id TEXT PRIMARY KEY,
gateway_id TEXT NOT NULL,
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
lease_ms INTEGER CHECK(lease_ms>0),
max_batch_size INTEGER CHECK(max_batch_size>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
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
CREATE TABLE "inst_sink_ext_modbus" (sink_id TEXT PRIMARY KEY,
unit_id INTEGER NOT NULL CHECK(unit_id BETWEEN 1 AND 247),
register_start INTEGER NOT NULL CHECK(register_start BETWEEN 0 AND 65535),
value_encoding TEXT NOT NULL,
quality_register_start INTEGER CHECK(quality_register_start BETWEEN 0 AND 65535),
quality_encoding TEXT NOT NULL DEFAULT 'separate_register' CHECK(quality_encoding='separate_register'),
quality_codes TEXT NOT NULL DEFAULT '{"good":0,"bad":1,"uncertain":2}' CHECK(json_valid(quality_codes) AND json_type(quality_codes)='object'),
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms BETWEEN 1 AND 30000),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "inst_sink_ext_redis" (sink_id TEXT PRIMARY KEY,
db_index INTEGER NOT NULL DEFAULT 0 CHECK(db_index>=0),
key_prefix TEXT,
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "meta_datatype"(dtype TEXT PRIMARY KEY NOT NULL,
category TEXT NOT NULL,
bit_width INTEGER,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_iec104_cot"(code INTEGER PRIMARY KEY NOT NULL,
name TEXT NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_iec104_type"(name TEXT PRIMARY KEY NOT NULL,
code INTEGER NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_protocol"(protocol TEXT PRIMARY KEY NOT NULL,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_protocol_datatype"(protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
size INTEGER NOT NULL CHECK(size>0),
description TEXT NOT NULL,
PRIMARY KEY(protocol,raw_dtype),
FOREIGN KEY(protocol) REFERENCES "meta_protocol"(protocol)) STRICT;
CREATE TABLE "meta_quantity"(name TEXT PRIMARY KEY NOT NULL,
base_unit TEXT NOT NULL,
FOREIGN KEY(base_unit) REFERENCES "meta_unit"(unit) DEFERRABLE INITIALLY DEFERRED) STRICT;
CREATE TABLE "meta_unit"(unit TEXT PRIMARY KEY NOT NULL,
symbol TEXT NOT NULL,
quantity TEXT NOT NULL REFERENCES "meta_quantity"(name),
scale_to_base REAL NOT NULL,
offset_to_base REAL NOT NULL) STRICT;
CREATE TABLE pt_business_point(name TEXT PRIMARY KEY NOT NULL,
dtype TEXT NOT NULL REFERENCES "meta_datatype"(dtype),
unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
description TEXT) STRICT;
CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL,
description TEXT);
CREATE TABLE "pt_member"(table_name TEXT NOT NULL,
point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
PRIMARY KEY(table_name,point_name,point_set_id),
FOREIGN KEY(table_name) REFERENCES pt_table(name),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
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
CREATE TABLE "pt_point_ext_ads" (point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
symbol TEXT NOT NULL CHECK(length(trim(symbol)) > 0),
index_group INTEGER CHECK(index_group BETWEEN 0 AND 4294967295),
index_offset INTEGER CHECK(index_offset BETWEEN 0 AND 4294967295),
PRIMARY KEY(point_name, point_set_id),
FOREIGN KEY(point_name, point_set_id) REFERENCES pt_point(name, set_id),
CHECK ((index_group IS NULL) = (index_offset IS NULL))) STRICT;
CREATE TABLE "pt_point_ext_iec104"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
ca INTEGER NOT NULL CHECK(ca BETWEEN 0 AND 65535),
ioa INTEGER NOT NULL CHECK(ioa BETWEEN 0 AND 16777215),
type TEXT NOT NULL REFERENCES "meta_iec104_type"(name),
command_mode TEXT,
confirmation TEXT,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
CREATE TABLE "pt_point_ext_modbus"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
register_type TEXT NOT NULL,
address INTEGER NOT NULL,
count INTEGER NOT NULL CHECK(count>0),
slave_id INTEGER NOT NULL,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
CREATE TABLE pt_point_group(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
"group" TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
PRIMARY KEY(point_name,point_set_id,"group"),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id) ON DELETE RESTRICT) STRICT;
CREATE TABLE "pt_set"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT) STRICT;
CREATE TABLE pt_table(name TEXT PRIMARY KEY NOT NULL,
protocol TEXT NOT NULL REFERENCES meta_protocol(protocol),
description TEXT) STRICT;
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
CHECK(max_inflight_per_sink<=max_inflight_global),
CHECK(retry_max_ms>=retry_base_ms),
CHECK(watchdog_interval_ms BETWEEN 500 AND 60000),
CHECK(max_event_records<=10000),
CHECK(max_samples_per_batch<=10000),
CHECK(max_batch_bytes<=16777216)) STRICT;
CREATE TABLE inst_broker (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 type TEXT NOT NULL CHECK(type='nats'),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
 description TEXT
) STRICT;
CREATE TABLE "dev_farm"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)));
CREATE TABLE "dev_group" ("group" TEXT NOT NULL CHECK(length(trim("group"))>0),
description TEXT, farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT, PRIMARY KEY(farm_id,"group"));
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
CREATE TABLE "task_commander" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 commander_id TEXT NOT NULL REFERENCES serv_commander(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 gateway_task_id TEXT NOT NULL REFERENCES task_gateway(id) ON DELETE RESTRICT,
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(commander_id,device_id)
 ) STRICT;
CREATE TABLE "task_data_generator" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 generator_id TEXT NOT NULL REFERENCES serv_data_generator(id) ON DELETE RESTRICT,
 scenario TEXT NOT NULL CHECK(json_valid(scenario) AND json_type(scenario)='object'),
 model_parameters TEXT NOT NULL CHECK(json_valid(model_parameters) AND json_type(model_parameters)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(generator_id,scenario)
 ) STRICT;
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
CREATE TABLE "meta_db_version" (
            version TEXT PRIMARY KEY NOT NULL CHECK(version='2.1.0')) STRICT;
INSERT INTO "meta_datatype" VALUES
('bool','boolean',1,'业务布尔值'),
('bytes','bytes',NULL,'字节序列'),
('float32','float',32,'32 位浮点数'),
('float64','float',64,'64 位浮点数'),
('int16','signed_integer',16,'16 位有符号整数'),
('int32','signed_integer',32,'32 位有符号整数'),
('int64','signed_integer',64,'64 位有符号整数'),
('int8','signed_integer',8,'8 位有符号整数'),
('string','string',NULL,'文本'),
('uint16','unsigned_integer',16,'16 位无符号整数'),
('uint32','unsigned_integer',32,'32 位无符号整数'),
('uint64','unsigned_integer',64,'64 位无符号整数'),
('uint8','unsigned_integer',8,'8 位无符号整数');
INSERT INTO "meta_iec104_cot" VALUES
(1,'periodic','周期传送'),
(2,'background','背景扫描'),
(3,'spontaneous','突发／自发传送'),
(4,'initialized','初始化'),
(5,'request','请求或被请求'),
(6,'activation','激活'),
(7,'activation_confirmation','激活确认'),
(8,'deactivation','停止激活'),
(9,'deactivation_confirmation','停止激活确认'),
(10,'activation_termination','激活终止'),
(11,'remote_command_feedback','远方命令引起的信息返回'),
(12,'local_command_feedback','当地命令引起的信息返回'),
(13,'file_transfer','文件传送'),
(20,'station_interrogation','总召唤响应'),
(21,'group_1_interrogation','第 1 组召唤响应'),
(22,'group_2_interrogation','第 2 组召唤响应'),
(23,'group_3_interrogation','第 3 组召唤响应'),
(24,'group_4_interrogation','第 4 组召唤响应'),
(25,'group_5_interrogation','第 5 组召唤响应'),
(26,'group_6_interrogation','第 6 组召唤响应'),
(27,'group_7_interrogation','第 7 组召唤响应'),
(28,'group_8_interrogation','第 8 组召唤响应'),
(29,'group_9_interrogation','第 9 组召唤响应'),
(30,'group_10_interrogation','第 10 组召唤响应'),
(31,'group_11_interrogation','第 11 组召唤响应'),
(32,'group_12_interrogation','第 12 组召唤响应'),
(33,'group_13_interrogation','第 13 组召唤响应'),
(34,'group_14_interrogation','第 14 组召唤响应'),
(35,'group_15_interrogation','第 15 组召唤响应'),
(36,'group_16_interrogation','第 16 组召唤响应'),
(37,'counter_interrogation','累计量总召唤响应'),
(38,'counter_group_1_interrogation','第 1 组累计量召唤响应'),
(39,'counter_group_2_interrogation','第 2 组累计量召唤响应'),
(40,'counter_group_3_interrogation','第 3 组累计量召唤响应'),
(41,'counter_group_4_interrogation','第 4 组累计量召唤响应'),
(44,'unknown_type','未知类型标识'),
(45,'unknown_cot','未知传送原因'),
(46,'unknown_ca','未知公共地址'),
(47,'unknown_ioa','未知信息对象地址');
INSERT INTO "meta_iec104_type" VALUES
('M_SP_NA_1',1,'单点遥信（不带时标）'),
('M_DP_NA_1',3,'双点遥信（不带时标）'),
('M_ME_NA_1',9,'归一化遥测值'),
('M_ME_NB_1',11,'标度化遥测值'),
('M_ME_NC_1',13,'短浮点遥测值'),
('M_IT_NA_1',15,'累计量'),
('M_SP_TB_1',30,'单点遥信（CP56Time2a 时标）'),
('M_ME_TD_1',34,'归一化遥测值（CP56Time2a 时标）'),
('M_ME_TE_1',35,'标度化遥测值（CP56Time2a 时标）'),
('M_ME_TF_1',36,'短浮点遥测值（CP56Time2a 时标）'),
('C_SC_NA_1',45,'单点命令'),
('C_DC_NA_1',46,'双点命令'),
('C_SE_NA_1',48,'归一化设定值命令'),
('C_SE_NB_1',49,'标度化设定值命令'),
('C_SE_NC_1',50,'短浮点设定值命令'),
('C_IC_NA_1',100,'总召唤命令'),
('C_CI_NA_1',101,'累计量召唤命令'),
('C_RD_NA_1',102,'读命令'),
('C_CS_NA_1',103,'时钟同步命令'),
('C_TS_NA_1',104,'测试命令'),
('C_RP_NA_1',105,'复位进程命令');
INSERT INTO "meta_protocol" VALUES
('ads','ADS（Automation Device Specification）是 Beckhoff TwinCAT 使用的工业设备通信协议，支持符号变量访问与通知。'),
('modbus','Modbus 是常见工业通信协议，通过寄存器和线圈组织数据；此处用于 Modbus TCP 类型测点。'),
('iec104','IEC 60870-5-104 是电力远动通信协议，基于 TCP/IP 传输遥测、遥信和控制报文。');
INSERT INTO "meta_protocol_datatype" VALUES
('modbus','float32',4,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('ads','REAL',4,'ADS 原始数据类型；长度来自原 ADS 扩展数据'),
('ads','BOOL',1,'ADS 原始数据类型；长度来自原 ADS 扩展数据'),
('modbus','uint16',2,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('modbus','int32',4,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('modbus','int16',2,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('iec104','bool',1,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('ads','DINT',4,'ADS 原始数据类型；长度来自原 ADS 扩展数据'),
('ads','INT',2,'ADS 原始数据类型；长度来自原 ADS 扩展数据'),
('iec104','int32',4,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('iec104','float32',4,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核'),
('ads','BYTE',1,'无符号 8 位'),
('ads','SINT',1,'有符号 8 位'),
('ads','USINT',1,'无符号 8 位'),
('ads','UINT',2,'无符号 16 位'),
('ads','WORD',2,'16 位位模式'),
('ads','UDINT',4,'无符号 32 位'),
('ads','DWORD',4,'32 位位模式'),
('ads','LREAL',8,'64 位浮点'),
('ads','LINT',8,'有符号 64 位'),
('ads','ULINT',8,'无符号 64 位'),
('ads','LWORD',8,'64 位位模式'),
('modbus','bool',1,'原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核');
INSERT INTO "meta_quantity" VALUES
('dimensionless','none'),
('ratio','ratio_one'),
('angle','radian'),
('solid_angle','steradian'),
('length','meter'),
('area','square_meter'),
('volume','cubic_meter'),
('time','second'),
('frequency','hertz'),
('angular_velocity','radian_per_second'),
('angular_acceleration','radian_per_second_squared'),
('velocity','meter_per_second'),
('acceleration','meter_per_second_squared'),
('jerk','meter_per_second_cubed'),
('mass','kilogram'),
('mass_flow','kilogram_per_second'),
('volume_flow','cubic_meter_per_second'),
('density','kilogram_per_cubic_meter'),
('specific_volume','cubic_meter_per_kilogram'),
('force','newton'),
('torque','newton_meter_torque'),
('moment_of_inertia','kilogram_square_meter'),
('pressure','pascal'),
('stress','pascal_stress'),
('strain','strain_one'),
('strain_rate','per_second_strain'),
('stiffness','newton_per_meter'),
('damping','newton_second_per_meter'),
('dynamic_viscosity','pascal_second'),
('kinematic_viscosity','square_meter_per_second'),
('surface_tension','newton_per_meter_surface'),
('energy','joule'),
('active_energy','watt_hour'),
('reactive_energy','var_hour'),
('apparent_energy','volt_ampere_hour'),
('power','watt_generic'),
('active_power','watt'),
('reactive_power','var'),
('apparent_power','volt_ampere'),
('power_factor','power_factor_one'),
('efficiency','efficiency_one'),
('temperature','kelvin'),
('temperature_difference','kelvin_difference'),
('heat_flow','watt_heat'),
('specific_heat_capacity','joule_per_kilogram_kelvin'),
('thermal_conductivity','watt_per_meter_kelvin'),
('heat_transfer_coefficient','watt_per_square_meter_kelvin'),
('thermal_resistance','kelvin_per_watt'),
('thermal_expansion_coefficient','per_kelvin'),
('specific_energy','joule_per_kilogram'),
('energy_density','joule_per_cubic_meter'),
('electric_current','ampere'),
('electric_voltage','volt'),
('electrical_resistance','ohm'),
('electrical_conductance','siemens'),
('resistivity','ohm_meter'),
('conductivity','siemens_per_meter'),
('electric_charge','coulomb'),
('capacitance','farad'),
('inductance','henry'),
('magnetic_flux','weber'),
('magnetic_flux_density','tesla'),
('magnetic_field_strength','ampere_per_meter'),
('magnetomotive_force','ampere_turn'),
('permeability','henry_per_meter'),
('permittivity','farad_per_meter'),
('electric_field_strength','volt_per_meter'),
('current_density','ampere_per_square_meter'),
('charge_density','coulomb_per_cubic_meter'),
('electric_flux_density','coulomb_per_square_meter'),
('frequency_rate','hertz_per_second'),
('voltage_rate','volt_per_second'),
('current_rate','ampere_per_second'),
('rotational_inertia','kilogram_square_meter_rotational'),
('information','bit'),
('data_rate','bit_per_second'),
('luminous_flux','lumen'),
('illuminance','lux'),
('humidity_ratio','kilogram_per_kilogram_dry_air'),
('relative_humidity','relative_humidity_one');
INSERT INTO "meta_unit" VALUES
('none','','dimensionless',1.0,0.0),
('ratio_one','','ratio',1.0,0.0),
('percent','%','ratio',0.01,0.0),
('permille','‰','ratio',0.001,0.0),
('ppm','ppm','ratio',1.0e-06,0.0),
('ppb','ppb','ratio',1.0e-09,0.0),
('radian','rad','angle',1.0,0.0),
('degree','°','angle',0.017453292519943296,0.0),
('arcminute','′','angle',0.00029088820866572158,0.0),
('arcsecond','″','angle',4.8481368110953598e-06,0.0),
('revolution','rev','angle',6.2831853071795862,0.0),
('steradian','sr','solid_angle',1.0,0.0),
('meter','m','length',1.0,0.0),
('millimeter','mm','length',0.001,0.0),
('micrometer','µm','length',1.0e-06,0.0),
('nanometer','nm','length',1.0e-09,0.0),
('centimeter','cm','length',0.01,0.0),
('kilometer','km','length',1000.0,0.0),
('inch','in','length',0.0254,0.0),
('foot','ft','length',0.3048,0.0),
('yard','yd','length',0.9144,0.0),
('mile','mi','length',1609.344,0.0),
('nautical_mile','nmi','length',1852.0,0.0),
('square_meter','m²','area',1.0,0.0),
('square_millimeter','mm²','area',1.0e-06,0.0),
('square_centimeter','cm²','area',0.0001,0.0),
('square_kilometer','km²','area',1000000.0,0.0),
('hectare','ha','area',10000.0,0.0),
('square_inch','in²','area',0.00064516,0.0),
('square_foot','ft²','area',0.09290304,0.0),
('cubic_meter','m³','volume',1.0,0.0),
('cubic_millimeter','mm³','volume',1.0e-09,0.0),
('cubic_centimeter','cm³','volume',1.0e-06,0.0),
('liter','L','volume',0.001,0.0),
('milliliter','mL','volume',1.0e-06,0.0),
('cubic_foot','ft³','volume',0.028316846592,0.0),
('us_gallon','gal(US)','volume',0.003785411784,0.0),
('second','s','time',1.0,0.0),
('millisecond','ms','time',0.001,0.0),
('microsecond','µs','time',1.0e-06,0.0),
('nanosecond','ns','time',1.0e-09,0.0),
('minute','min','time',60.0,0.0),
('hour','h','time',3600.0,0.0),
('day','d','time',86400.0,0.0),
('week','wk','time',604800.0,0.0),
('hertz','Hz','frequency',1.0,0.0),
('millihertz','mHz','frequency',0.001,0.0),
('kilohertz','kHz','frequency',1000.0,0.0),
('megahertz','MHz','frequency',1000000.0,0.0),
('gigahertz','GHz','frequency',1000000000.0,0.0),
('rpm','r/min','frequency',0.016666666666666666,0.0),
('radian_per_second','rad/s','angular_velocity',1.0,0.0),
('degree_per_second','°/s','angular_velocity',0.017453292519943296,0.0),
('revolution_per_minute','rev/min','angular_velocity',0.10471975511965977,0.0),
('radian_per_second_squared','rad/s²','angular_acceleration',1.0,0.0),
('degree_per_second_squared','°/s²','angular_acceleration',0.017453292519943296,0.0),
('meter_per_second','m/s','velocity',1.0,0.0),
('millimeter_per_second','mm/s','velocity',0.001,0.0),
('kilometer_per_hour','km/h','velocity',0.27777777777777779,0.0),
('mile_per_hour','mph','velocity',0.44704,0.0),
('knot','kn','velocity',0.51444444444444448,0.0),
('foot_per_second','ft/s','velocity',0.3048,0.0),
('meter_per_second_squared','m/s²','acceleration',1.0,0.0),
('millimeter_per_second_squared','mm/s²','acceleration',0.001,0.0),
('standard_gravity','g₀','acceleration',9.80665,0.0),
('galileo','Gal','acceleration',0.01,0.0),
('meter_per_second_cubed','m/s³','jerk',1.0,0.0),
('kilogram','kg','mass',1.0,0.0),
('gram','g','mass',0.001,0.0),
('milligram','mg','mass',1.0e-06,0.0),
('microgram','µg','mass',1.0e-09,0.0),
('tonne','t','mass',1000.0,0.0),
('pound_mass','lb','mass',0.45359237,0.0),
('ounce','oz','mass',0.028349523125,0.0),
('kilogram_per_second','kg/s','mass_flow',1.0,0.0),
('kilogram_per_hour','kg/h','mass_flow',0.00027777777777777778,0.0),
('tonne_per_hour','t/h','mass_flow',0.27777777777777779,0.0),
('gram_per_second','g/s','mass_flow',0.001,0.0),
('cubic_meter_per_second','m³/s','volume_flow',1.0,0.0),
('cubic_meter_per_hour','m³/h','volume_flow',0.00027777777777777778,0.0),
('liter_per_second','L/s','volume_flow',0.001,0.0),
('liter_per_minute','L/min','volume_flow',1.6666666666666668e-05,0.0),
('us_gallon_per_minute','gpm','volume_flow',6.30901964e-05,0.0),
('kilogram_per_cubic_meter','kg/m³','density',1.0,0.0),
('gram_per_cubic_centimeter','g/cm³','density',1000.0,0.0),
('kilogram_per_liter','kg/L','density',1000.0,0.0),
('cubic_meter_per_kilogram','m³/kg','specific_volume',1.0,0.0),
('newton','N','force',1.0,0.0),
('millinewton','mN','force',0.001,0.0),
('kilonewton','kN','force',1000.0,0.0),
('meganewton','MN','force',1000000.0,0.0),
('kilogram_force','kgf','force',9.80665,0.0),
('pound_force','lbf','force',4.4482216152605,0.0),
('newton_meter_torque','N·m','torque',1.0,0.0),
('kilonewton_meter_torque','kN·m','torque',1000.0,0.0),
('newton_millimeter_torque','N·mm','torque',0.001,0.0),
('pound_force_foot','lbf·ft','torque',1.3558179483314004,0.0),
('kilogram_square_meter','kg·m²','moment_of_inertia',1.0,0.0),
('gram_square_centimeter','g·cm²','moment_of_inertia',1.0e-07,0.0),
('pascal','Pa','pressure',1.0,0.0),
('kilopascal','kPa','pressure',1000.0,0.0),
('megapascal','MPa','pressure',1000000.0,0.0),
('gigapascal','GPa','pressure',1000000000.0,0.0),
('bar','bar','pressure',100000.0,0.0),
('millibar','mbar','pressure',100.0,0.0),
('standard_atmosphere','atm','pressure',101325.0,0.0),
('torr','Torr','pressure',133.32236842105263,0.0),
('psi','psi','pressure',6894.757293168,0.0),
('pascal_stress','Pa','stress',1.0,0.0),
('megapascal_stress','MPa','stress',1000000.0,0.0),
('gigapascal_stress','GPa','stress',1000000000.0,0.0),
('strain_one','1','strain',1.0,0.0),
('microstrain','µε','strain',1.0e-06,0.0),
('millistrain','mε','strain',0.001,0.0),
('percent_strain','%','strain',0.01,0.0),
('per_second_strain','s⁻¹','strain_rate',1.0,0.0),
('newton_per_meter','N/m','stiffness',1.0,0.0),
('kilonewton_per_meter','kN/m','stiffness',1000.0,0.0),
('newton_per_millimeter','N/mm','stiffness',1000.0,0.0),
('newton_second_per_meter','N·s/m','damping',1.0,0.0),
('kilonewton_second_per_meter','kN·s/m','damping',1000.0,0.0),
('pascal_second','Pa·s','dynamic_viscosity',1.0,0.0),
('millipascal_second','mPa·s','dynamic_viscosity',0.001,0.0),
('centipoise','cP','dynamic_viscosity',0.001,0.0),
('poise','P','dynamic_viscosity',0.1,0.0),
('square_meter_per_second','m²/s','kinematic_viscosity',1.0,0.0),
('centistokes','cSt','kinematic_viscosity',1.0e-06,0.0),
('stokes','St','kinematic_viscosity',0.0001,0.0),
('newton_per_meter_surface','N/m','surface_tension',1.0,0.0),
('millinewton_per_meter_surface','mN/m','surface_tension',0.001,0.0),
('joule','J','energy',1.0,0.0),
('millijoule','mJ','energy',0.001,0.0),
('kilojoule','kJ','energy',1000.0,0.0),
('megajoule','MJ','energy',1000000.0,0.0),
('gigajoule','GJ','energy',1000000000.0,0.0),
('calorie_thermochemical','cal','energy',4.184,0.0),
('kilocalorie_thermochemical','kcal','energy',4184.0,0.0),
('btu_it','BTU','energy',1055.05585262,0.0),
('electronvolt','eV','energy',1.602176634e-19,0.0),
('watt_hour','Wh','active_energy',1.0,0.0),
('kilowatt_hour','kWh','active_energy',1000.0,0.0),
('megawatt_hour','MWh','active_energy',1000000.0,0.0),
('gigawatt_hour','GWh','active_energy',1000000000.0,0.0),
('joule_active_energy','J','active_energy',0.00027777777777777778,0.0),
('var_hour','varh','reactive_energy',1.0,0.0),
('kilovar_hour','kvarh','reactive_energy',1000.0,0.0),
('megavar_hour','Mvarh','reactive_energy',1000000.0,0.0),
('volt_ampere_hour','VAh','apparent_energy',1.0,0.0),
('kilovolt_ampere_hour','kVAh','apparent_energy',1000.0,0.0),
('megavolt_ampere_hour','MVAh','apparent_energy',1000000.0,0.0),
('watt_generic','W','power',1.0,0.0),
('kilowatt_generic','kW','power',1000.0,0.0),
('megawatt_generic','MW','power',1000000.0,0.0),
('horsepower_mechanical','hp','power',745.69987158227025,0.0),
('watt','W','active_power',1.0,0.0),
('milliwatt','mW','active_power',0.001,0.0),
('kilowatt','kW','active_power',1000.0,0.0),
('megawatt','MW','active_power',1000000.0,0.0),
('gigawatt','GW','active_power',1000000000.0,0.0),
('var','var','reactive_power',1.0,0.0),
('kilovar','kvar','reactive_power',1000.0,0.0),
('megavar','Mvar','reactive_power',1000000.0,0.0),
('volt_ampere','VA','apparent_power',1.0,0.0),
('kilovolt_ampere','kVA','apparent_power',1000.0,0.0),
('megavolt_ampere','MVA','apparent_power',1000000.0,0.0),
('power_factor_one','1','power_factor',1.0,0.0),
('power_factor_percent','%','power_factor',0.01,0.0),
('efficiency_one','1','efficiency',1.0,0.0),
('efficiency_percent','%','efficiency',0.01,0.0),
('kelvin','K','temperature',1.0,0.0),
('celsius','°C','temperature',1.0,273.15),
('fahrenheit','°F','temperature',0.55555555555555558,255.37222222222221),
('rankine','°R','temperature',0.55555555555555558,0.0),
('kelvin_difference','K','temperature_difference',1.0,0.0),
('celsius_difference','°C','temperature_difference',1.0,0.0),
('fahrenheit_difference','°F','temperature_difference',0.55555555555555558,0.0),
('watt_heat','W','heat_flow',1.0,0.0),
('kilowatt_heat','kW','heat_flow',1000.0,0.0),
('btu_per_hour','BTU/h','heat_flow',0.29307107017222223,0.0),
('joule_per_kilogram_kelvin','J/(kg·K)','specific_heat_capacity',1.0,0.0),
('kilojoule_per_kilogram_kelvin','kJ/(kg·K)','specific_heat_capacity',1000.0,0.0),
('watt_per_meter_kelvin','W/(m·K)','thermal_conductivity',1.0,0.0),
('watt_per_square_meter_kelvin','W/(m²·K)','heat_transfer_coefficient',1.0,0.0),
('kelvin_per_watt','K/W','thermal_resistance',1.0,0.0),
('per_kelvin','K⁻¹','thermal_expansion_coefficient',1.0,0.0),
('micro_per_kelvin','µ/K','thermal_expansion_coefficient',1.0e-06,0.0),
('joule_per_kilogram','J/kg','specific_energy',1.0,0.0),
('kilojoule_per_kilogram','kJ/kg','specific_energy',1000.0,0.0),
('watt_hour_per_kilogram','Wh/kg','specific_energy',3600.0,0.0),
('joule_per_cubic_meter','J/m³','energy_density',1.0,0.0),
('watt_hour_per_liter','Wh/L','energy_density',3600000.0,0.0),
('ampere','A','electric_current',1.0,0.0),
('microampere','µA','electric_current',1.0e-06,0.0),
('milliampere','mA','electric_current',0.001,0.0),
('kiloampere','kA','electric_current',1000.0,0.0),
('volt','V','electric_voltage',1.0,0.0),
('microvolt','µV','electric_voltage',1.0e-06,0.0),
('millivolt','mV','electric_voltage',0.001,0.0),
('kilovolt','kV','electric_voltage',1000.0,0.0),
('megavolt','MV','electric_voltage',1000000.0,0.0),
('ohm','Ω','electrical_resistance',1.0,0.0),
('milliohm','mΩ','electrical_resistance',0.001,0.0),
('microohm','µΩ','electrical_resistance',1.0e-06,0.0),
('kiloohm','kΩ','electrical_resistance',1000.0,0.0),
('megaohm','MΩ','electrical_resistance',1000000.0,0.0),
('siemens','S','electrical_conductance',1.0,0.0),
('millisiemens','mS','electrical_conductance',0.001,0.0),
('microsiemens','µS','electrical_conductance',1.0e-06,0.0),
('ohm_meter','Ω·m','resistivity',1.0,0.0),
('ohm_millimeter_squared_per_meter','Ω·mm²/m','resistivity',1.0e-06,0.0),
('siemens_per_meter','S/m','conductivity',1.0,0.0),
('millisiemens_per_centimeter','mS/cm','conductivity',0.1,0.0),
('coulomb','C','electric_charge',1.0,0.0),
('millicoulomb','mC','electric_charge',0.001,0.0),
('ampere_hour','Ah','electric_charge',3600.0,0.0),
('milliampere_hour','mAh','electric_charge',3.6,0.0),
('farad','F','capacitance',1.0,0.0),
('millifarad','mF','capacitance',0.001,0.0),
('microfarad','µF','capacitance',1.0e-06,0.0),
('nanofarad','nF','capacitance',1.0e-09,0.0),
('picofarad','pF','capacitance',1.0e-12,0.0),
('henry','H','inductance',1.0,0.0),
('millihenry','mH','inductance',0.001,0.0),
('microhenry','µH','inductance',1.0e-06,0.0),
('nanohenry','nH','inductance',1.0e-09,0.0),
('weber','Wb','magnetic_flux',1.0,0.0),
('milliweber','mWb','magnetic_flux',0.001,0.0),
('tesla','T','magnetic_flux_density',1.0,0.0),
('millitesla','mT','magnetic_flux_density',0.001,0.0),
('microtesla','µT','magnetic_flux_density',1.0e-06,0.0),
('gauss','G','magnetic_flux_density',0.0001,0.0),
('ampere_per_meter','A/m','magnetic_field_strength',1.0,0.0),
('kiloampere_per_meter','kA/m','magnetic_field_strength',1000.0,0.0),
('oersted','Oe','magnetic_field_strength',79.577471545947674,0.0),
('ampere_turn','A·turn','magnetomotive_force',1.0,0.0),
('kiloampere_turn','kA·turn','magnetomotive_force',1000.0,0.0),
('henry_per_meter','H/m','permeability',1.0,0.0),
('farad_per_meter','F/m','permittivity',1.0,0.0),
('volt_per_meter','V/m','electric_field_strength',1.0,0.0),
('kilovolt_per_meter','kV/m','electric_field_strength',1000.0,0.0),
('kilovolt_per_millimeter','kV/mm','electric_field_strength',1000000.0,0.0),
('ampere_per_square_meter','A/m²','current_density',1.0,0.0),
('ampere_per_square_millimeter','A/mm²','current_density',1000000.0,0.0),
('coulomb_per_cubic_meter','C/m³','charge_density',1.0,0.0),
('coulomb_per_square_meter','C/m²','electric_flux_density',1.0,0.0),
('hertz_per_second','Hz/s','frequency_rate',1.0,0.0),
('millihertz_per_second','mHz/s','frequency_rate',0.001,0.0),
('volt_per_second','V/s','voltage_rate',1.0,0.0),
('kilovolt_per_second','kV/s','voltage_rate',1000.0,0.0),
('ampere_per_second','A/s','current_rate',1.0,0.0),
('kilogram_square_meter_rotational','kg·m²','rotational_inertia',1.0,0.0),
('bit','bit','information',1.0,0.0),
('byte','B','information',8.0,0.0),
('kilobit','kbit','information',1000.0,0.0),
('megabit','Mbit','information',1000000.0,0.0),
('kilobyte','kB','information',8000.0,0.0),
('megabyte','MB','information',8000000.0,0.0),
('kibibyte','KiB','information',8192.0,0.0),
('mebibyte','MiB','information',8388608.0,0.0),
('bit_per_second','bit/s','data_rate',1.0,0.0),
('kilobit_per_second','kbit/s','data_rate',1000.0,0.0),
('megabit_per_second','Mbit/s','data_rate',1000000.0,0.0),
('gigabit_per_second','Gbit/s','data_rate',1000000000.0,0.0),
('lumen','lm','luminous_flux',1.0,0.0),
('lux','lx','illuminance',1.0,0.0),
('kilogram_per_kilogram_dry_air','kg/kg','humidity_ratio',1.0,0.0),
('gram_per_kilogram_dry_air','g/kg','humidity_ratio',0.001,0.0),
('relative_humidity_one','1','relative_humidity',1.0,0.0),
('relative_humidity_percent','%RH','relative_humidity',0.01,0.0);
INSERT INTO "serv_configuration" VALUES
('configuration','configuration','configuration',51060,'127.0.0.1','main 72face1226c8713f477efa57ad58d2954a09fd71：deploy/configuration/service_configuration_v1.1.0.yaml；本地 SQLite 引导设计；设计样例，非实际激活证明。','/var/lib/wind-hub/configuration/configuration.db','/var/backups/wind-hub/configuration',1048576,10000,1,32,100,16);
INSERT INTO "meta_db_version" VALUES
('2.1.0');
CREATE TRIGGER dev_model_update_guard BEFORE UPDATE OF point_table_name ON dev_model
 WHEN EXISTS(SELECT 1 FROM inst_device WHERE model_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'model referenced by device'); END;
CREATE TRIGGER inst_dev_ext_ads_insert_guard BEFORE INSERT ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_ads_update_guard BEFORE UPDATE ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_iec104_insert_guard BEFORE INSERT ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_iec104_update_guard BEFORE UPDATE ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_modbus_insert_guard BEFORE INSERT ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_modbus_update_guard BEFORE UPDATE ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_sink_ext_gateway_insert_guard BEFORE INSERT ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_gateway_update_guard BEFORE UPDATE ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_kafka_insert_guard BEFORE INSERT ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_kafka_update_guard BEFORE UPDATE ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_modbus_insert_guard BEFORE INSERT ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_modbus_update_guard BEFORE UPDATE ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_redis_insert_guard BEFORE INSERT ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_redis_update_guard BEFORE UPDATE ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_kind_guard BEFORE UPDATE OF target_type ON inst_sink
 WHEN NEW.target_type!=OLD.target_type
 BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM "inst_sink_ext_kafka" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_redis" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_gateway" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_modbus" WHERE sink_id=OLD.id)
 THEN RAISE(ABORT,'sink extension exists') END; END;
CREATE TRIGGER meta_protocol_dtype_guard BEFORE UPDATE ON "meta_protocol_datatype" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE protocol=OLD.protocol AND raw_dtype=OLD.raw_dtype) THEN RAISE(ABORT,'referenced protocol dtype') END;END;
CREATE TRIGGER meta_unit_update_guard BEFORE UPDATE OF quantity,symbol,scale_to_base,offset_to_base,unit ON "meta_unit" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE raw_unit=OLD.unit) OR EXISTS(SELECT 1 FROM pt_business_point WHERE unit=OLD.unit) OR EXISTS(SELECT 1 FROM "meta_quantity" WHERE base_unit=OLD.unit) THEN RAISE(ABORT,'referenced Unit') END;END;
CREATE TRIGGER pt_business_point_update_guard BEFORE UPDATE OF dtype,unit,name ON pt_business_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE business_point_name=OLD.name) THEN RAISE(ABORT,'referenced BusinessPoint') END;END;
CREATE TRIGGER pt_member_ads_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='ads' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_ads" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing ADS extension'); END;
CREATE TRIGGER pt_member_extension_update_guard BEFORE UPDATE ON pt_member BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_point p WHERE p.name=NEW.point_name AND p.set_id=NEW.point_set_id AND ((p.protocol='ads' AND EXISTS(SELECT 1 FROM "pt_point_ext_ads" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='modbus' AND EXISTS(SELECT 1 FROM "pt_point_ext_modbus" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='iec104' AND EXISTS(SELECT 1 FROM "pt_point_ext_iec104" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)))) THEN RAISE(ABORT,'missing protocol extension') END; END;
CREATE TRIGGER pt_member_iec_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='iec104' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_iec104" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing IEC104 extension'); END;
CREATE TRIGGER pt_member_insert_guard BEFORE INSERT ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
CREATE TRIGGER pt_member_modbus_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='modbus' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_modbus" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing Modbus extension'); END;
CREATE TRIGGER pt_member_update_guard BEFORE UPDATE ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name AND m.rowid<>OLD.rowid) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
CREATE TRIGGER pt_point_delete_guard BEFORE DELETE ON pt_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member WHERE point_name=OLD.name AND point_set_id=OLD.set_id) THEN RAISE(ABORT,'referenced Point') END;END;
CREATE TRIGGER pt_point_ext_ads_guard BEFORE INSERT ON "pt_point_ext_ads" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong ADS protocol');END;
CREATE TRIGGER pt_point_ext_ads_protect_delete BEFORE DELETE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_ads_protect_update BEFORE UPDATE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_ads_update_protocol_guard BEFORE UPDATE ON pt_point_ext_ads WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_ext_iec104_guard BEFORE INSERT ON "pt_point_ext_iec104" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong IEC104 protocol');END;
CREATE TRIGGER pt_point_ext_iec104_protect_delete BEFORE DELETE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_iec104_protect_update BEFORE UPDATE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_iec104_update_protocol_guard BEFORE UPDATE ON pt_point_ext_iec104 WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_ext_modbus_guard BEFORE INSERT ON "pt_point_ext_modbus" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong Modbus protocol');END;
CREATE TRIGGER pt_point_ext_modbus_protect_delete BEFORE DELETE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_modbus_protect_update BEFORE UPDATE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_modbus_update_protocol_guard BEFORE UPDATE ON pt_point_ext_modbus WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_update_guard BEFORE UPDATE OF name,set_id,protocol,raw_dtype,business_point_name,raw_unit,scale,offset,description ON pt_point BEGIN SELECT RAISE(ABORT,'Point immutable'); END;
CREATE TRIGGER pt_table_protocol_guard BEFORE UPDATE OF protocol ON pt_table WHEN NEW.protocol<>OLD.protocol AND (EXISTS(SELECT 1 FROM pt_member WHERE table_name=OLD.name) OR EXISTS(SELECT 1 FROM dev_model WHERE point_table_name=OLD.name)) BEGIN SELECT RAISE(ABORT,'referenced PointTable protocol'); END;
CREATE TRIGGER serv_commander_nats_urls_insert_guard BEFORE INSERT ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;
CREATE TRIGGER serv_commander_nats_urls_update_guard BEFORE UPDATE ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;
CREATE TRIGGER serv_storage_type_mapping_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
CREATE TRIGGER serv_storage_type_mapping_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
CREATE TRIGGER inst_device_scope_insert
                BEFORE INSERT ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;
CREATE TRIGGER task_collector_scope_insert
                BEFORE INSERT ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;
CREATE TRIGGER task_delivery_scope_insert
                BEFORE INSERT ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_gateway_scope_insert
                BEFORE INSERT ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_commander_scope_insert
                BEFORE INSERT ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_data_generator_scope_insert
                BEFORE INSERT ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;
CREATE TRIGGER inst_device_scope_update
                BEFORE UPDATE ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;
CREATE TRIGGER task_collector_scope_update
                BEFORE UPDATE ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;
CREATE TRIGGER task_delivery_scope_update
                BEFORE UPDATE ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_gateway_scope_update
                BEFORE UPDATE ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_commander_scope_update
                BEFORE UPDATE ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_data_generator_scope_update
                BEFORE UPDATE ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;
CREATE VIEW serv_collector_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_collector s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_sink_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_sink s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_commander_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_commander s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_gateway_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_gateway s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_data_generator_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_data_generator s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_storage_view AS SELECT s.* FROM serv_storage s;
CREATE VIEW serv_configuration_view AS SELECT s.* FROM serv_configuration s;
CREATE VIEW serv_storage_farm_view AS
            SELECT sf.storage_id,sf.farm_id,f.name AS farm_name,
            f.enabled AS farm_enabled, s.enabled AS storage_enabled,
            (f.enabled=1 AND s.enabled=1) AS accept_new_data
            FROM serv_storage_farm sf
            JOIN dev_farm f ON f.id=sf.farm_id
            JOIN serv_storage s ON s.id=sf.storage_id;
CREATE VIEW dev_farm_view AS
            SELECT f.id AS farm_id, f.name AS farm_name, f.enabled,
            count(d.id) AS device_count,
            count(CASE WHEN d.enabled=1 THEN 1 END) AS enabled_device_count
            FROM dev_farm f LEFT JOIN inst_device d ON d.farm_id=f.id
            GROUP BY f.id;
CREATE VIEW inst_device_view AS
            SELECT d.*, f.name AS farm_name,m.device_type,m.point_table_name
            FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id
            JOIN dev_model m ON m.id=d.model_id;
CREATE VIEW inst_sink_view AS SELECT s.id AS sink_id,s.target_type,s.hostname,s.ip,s.port,s.enabled,k.bootstrap_servers,k.topic,k.acks,k.enable_idempotence,k.write_timeout_ms AS kafka_write_timeout_ms,k.key_field,k.business_duplicate_policy,k.dedup_identity_fields,r.db_index,r.key_prefix,r.write_timeout_ms AS redis_write_timeout_ms,g.gateway_id,g.write_timeout_ms AS gateway_write_timeout_ms,g.lease_ms,g.max_batch_size,b.unit_id,b.register_start,b.value_encoding,b.quality_register_start,b.quality_encoding,b.quality_codes,b.write_timeout_ms AS modbus_write_timeout_ms,s.description FROM inst_sink s LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=s.id AND s.target_type='kafka' LEFT JOIN inst_sink_ext_redis r ON r.sink_id=s.id AND s.target_type='redis' LEFT JOIN inst_sink_ext_gateway g ON g.sink_id=s.id AND s.target_type='gateway' LEFT JOIN inst_sink_ext_modbus b ON b.sink_id=s.id AND s.target_type='modbus_tcp';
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
CREATE VIEW task_collector_view AS
            SELECT t.*,c.farm_id,f.name AS farm_name,f.enabled AS farm_enabled,
            c.enabled AS service_enabled,
            (f.enabled=1 AND c.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id
            JOIN dev_farm f ON f.id=c.farm_id;
CREATE VIEW task_delivery_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,
            s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            k.target_type FROM task_delivery t
            JOIN serv_sink s ON s.id=t.sink_service_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_sink k ON k.id=t.sink_id;
CREATE VIEW task_gateway_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            d.protocol AS device_protocol FROM task_gateway t
            JOIN serv_gateway s ON s.id=t.gateway_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_device d ON d.id=t.device_id;
CREATE VIEW task_commander_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            g.gateway_id AS gateway_service_id
            FROM task_commander t JOIN serv_commander s ON s.id=t.commander_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN task_gateway g ON g.id=t.gateway_task_id;
CREATE VIEW task_data_generator_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_data_generator t JOIN serv_data_generator s ON s.id=t.generator_id
            JOIN dev_farm f ON f.id=s.farm_id;
CREATE UNIQUE INDEX ux_energy_manager_point_scope_role
 ON serv_energy_manager_point(service_id,scope,COALESCE(device_id,''),point_role,channel);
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
