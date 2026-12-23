PRAGMA user_version=3;
CREATE TABLE ee_event(
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, task_id TEXT NOT NULL, farm_id TEXT NOT NULL,
 object_id TEXT NOT NULL, target_scope TEXT NOT NULL, rule_id TEXT NOT NULL, basis_version TEXT NOT NULL,
 algorithm_id TEXT NOT NULL, algorithm_hash TEXT NOT NULL, config_hash TEXT NOT NULL,
 start_us INTEGER NOT NULL, end_us INTEGER NOT NULL CHECK(end_us>start_us), event_key TEXT NOT NULL UNIQUE,
 event_type TEXT NOT NULL, original TEXT NOT NULL, trial_id TEXT, sample_count INTEGER NOT NULL CHECK(sample_count>=0),
 expected_count INTEGER, source TEXT NOT NULL CHECK(source IN ('ONLINE','REPLAY')), computed_at INTEGER NOT NULL,
 quality TEXT NOT NULL, result TEXT NOT NULL CHECK(json_valid(result))
) STRICT;
CREATE INDEX ee_lookup ON ee_event(farm_id,object_id,start_us,id);
CREATE INDEX ee_task ON ee_event(farm_id,task_id,object_id,start_us);
CREATE TABLE ee_checkpoint(source TEXT,partition_id INTEGER,next_offset INTEGER NOT NULL,watermark INTEGER NOT NULL,PRIMARY KEY(source,partition_id)) STRICT;
CREATE TABLE ee_pending(task_id TEXT,object_id TEXT,source TEXT,partition_id INTEGER,offset_id INTEGER,
 until_us INTEGER NOT NULL,basis BLOB NOT NULL,rule BLOB NOT NULL,task BLOB NOT NULL,engine TEXT NOT NULL,
 state BLOB NOT NULL,PRIMARY KEY(task_id,object_id,source,partition_id)) STRICT;
CREATE TABLE ee_operation(actor TEXT NOT NULL,farm_id TEXT NOT NULL,method TEXT NOT NULL,request_id TEXT NOT NULL,
 digest TEXT NOT NULL,reply BLOB NOT NULL,at_ms INTEGER NOT NULL,id TEXT UNIQUE,state TEXT,revision TEXT,
 PRIMARY KEY(actor,farm_id,method,request_id)) STRICT;
CREATE INDEX ee_wait ON ee_operation(state,at_ms);
CREATE TABLE ee_late_sample(
 farm_id TEXT,task_id TEXT,object_id TEXT,source TEXT,partition_id INTEGER,offset_id INTEGER NOT NULL,
 point_id TEXT,sample_id TEXT,record_id TEXT NOT NULL,sample_us INTEGER NOT NULL,watermark_us INTEGER NOT NULL,
 fingerprint TEXT NOT NULL,config_hash TEXT NOT NULL,
 PRIMARY KEY(farm_id,task_id,object_id,source,point_id,sample_id),
 UNIQUE(farm_id,task_id,object_id,source,point_id,record_id)
) STRICT;
CREATE INDEX ee_late_scope ON ee_late_sample(farm_id,task_id,object_id,sample_us);
