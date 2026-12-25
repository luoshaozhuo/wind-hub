-- 仅用于在空白 2.3 模板上构造结构校验基准。实际配置迁移由 compile_tasks.py 完成。
DROP TABLE task_delivery;
DROP TABLE task_collector;
DROP TABLE serv_collector;
DROP TABLE meta_db_version;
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
 collector_task_id TEXT NOT NULL REFERENCES task_collector(id), retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) AND retired+enabled<=1), CHECK(enabled=0 OR (point_group IS NOT NULL AND point_group!='unclassified')),
 CHECK((delivery_mode='realtime' AND policy IS NOT NULL AND period_ms IS NOT NULL) OR (delivery_mode='reliable' AND policy IS NULL AND period_ms IS NULL)),
 CHECK((delivery_mode='realtime' AND retry_base_ms IS NULL AND retry_max_ms IS NULL) OR delivery_mode='reliable')
) STRICT;
CREATE TABLE "task_collector" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
 interval_ms INTEGER NOT NULL CHECK(interval_ms>0),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 model_id TEXT NOT NULL REFERENCES dev_model(id), point_snapshot BLOB NOT NULL, retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) AND retired+enabled<=1)
) STRICT;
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
"metrics_pending_capacity" INTEGER NOT NULL CHECK(metrics_pending_capacity>0)) STRICT;
CREATE TRIGGER task_collector_scope_insert
                BEFORE INSERT ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;
CREATE TRIGGER task_collector_scope_update
                BEFORE UPDATE ON task_collector BEGIN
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
                  AND g."group"=NEW.device_group AND EXISTS(SELECT 1 FROM task_collector a WHERE a.id=NEW.collector_task_id AND a.collector_id=c.id AND a.device_group=NEW.device_group)
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_delivery_scope_update
                BEFORE UPDATE ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND EXISTS(SELECT 1 FROM task_collector a WHERE a.id=NEW.collector_task_id AND a.collector_id=c.id AND a.device_group=NEW.device_group)
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_collector_immutable BEFORE UPDATE OF id,collector_id,device_group,point_group,interval_ms,model_id,point_snapshot ON task_collector BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_collector_retain BEFORE DELETE ON task_collector BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_collector_retired BEFORE UPDATE ON task_collector WHEN OLD.retired=1 BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_delivery_immutable BEFORE UPDATE OF id,sink_service_id,collector_id,device_group,point_group,sink_id,data_level,delivery_mode,policy,period_ms,absolute_threshold,relative_threshold,max_age_ms,retry_base_ms,retry_max_ms,dead_letter_subject,target_mappings,collector_task_id ON task_delivery BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_delivery_retain BEFORE DELETE ON task_delivery BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_delivery_retired BEFORE UPDATE ON task_delivery WHEN OLD.retired=1 BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE UNIQUE INDEX one_active_source ON task_collector(collector_id,device_group,model_id) WHERE retired=0;
CREATE TABLE meta_db_version(version TEXT PRIMARY KEY NOT NULL CHECK(version='2.4.0')) STRICT;
