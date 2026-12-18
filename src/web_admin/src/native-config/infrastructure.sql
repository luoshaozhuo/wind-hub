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
