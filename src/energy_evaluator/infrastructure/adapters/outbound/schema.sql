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
CREATE TABLE ee_operation(actor TEXT NOT NULL,farm_id TEXT NOT NULL,method TEXT NOT NULL,request_id TEXT NOT NULL,
 digest TEXT NOT NULL,reply BLOB NOT NULL,at_ms INTEGER NOT NULL,id TEXT UNIQUE,state TEXT,revision TEXT,
 PRIMARY KEY(actor,farm_id,method,request_id)) STRICT;
CREATE INDEX ee_wait ON ee_operation(state,at_ms);

CREATE TABLE ee_coverage(
 farm TEXT NOT NULL, scope TEXT NOT NULL, task TEXT NOT NULL, target TEXT NOT NULL,
 binding_hash TEXT NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL CHECK(last>first),
 status TEXT NOT NULL, events INTEGER, samples INTEGER NOT NULL, pending INTEGER NOT NULL,
 reason TEXT NOT NULL, checked INTEGER NOT NULL, retry INTEGER NOT NULL, revision INTEGER NOT NULL,
 fingerprint TEXT NOT NULL, state BLOB, algorithm TEXT NOT NULL, violation REAL NOT NULL, energy REAL NOT NULL,
 PRIMARY KEY(farm,task,target,binding_hash,first)
) STRICT;
CREATE INDEX ee_due ON ee_coverage(task,target,binding_hash,retry);
CREATE TABLE ee_revision(
 farm TEXT NOT NULL,task TEXT NOT NULL,target TEXT NOT NULL,binding_hash TEXT NOT NULL,
 first INTEGER NOT NULL, revision INTEGER NOT NULL, evidence TEXT NOT NULL,
 PRIMARY KEY(farm,task,target,binding_hash,first,revision)
) STRICT;
