from deployment.application.use_cases.plan import _validate_kafka_storage,DeploymentError
from pathlib import Path
import os,hashlib,yaml
p=Path(os.environ['e'])
def state(name):
 rows=(p/name).read_text().splitlines()
 records=[x for x in rows if x.startswith('Partition:')]
 assert len(records)==60 and {r.split()[-1] for r in records}=={f'lf3i61-{i}' for i in range(1,61)}
 for r in records:print(name,r.split()[0],r.split()[1],hashlib.sha256(r.split()[-1].encode()).hexdigest())
 return [l.split()[:6] for l in rows if l.startswith(('Topic: ar140','audit ','cluster.id=','directory.id=','Partition:'))]
assert state('kafka.before')==state('kafka.after')
env=yaml.safe_load(Path('deploy/compose.yaml').read_text())['services']['kafka']['environment']
env={k:v for k,v in env.items() if k in ('KAFKA_LOG_DIRS','KAFKA_METADATA_LOG_DIR')}
env['CLUSTER_ID']='hzDQ9irSiPxvQoAcZr3Sag'
root=env['KAFKA_LOG_DIRS']
m={'target':root,'source':'kafka-data','type':'volume'}
vol={'kafka-data':{'name':'ar140.lf3i61'}}
for name,mut,ms,current in [('missing',{},[],env),('wrong',{},[dict(m,target='/tmp')],env),('readonly',{},[dict(m,read_only=True)],env),('legacy',{},[m],dict(env,KAFKA_LOG_DIRS='/tmp/kafka-logs')),('cluster',{},[m],dict(env,CLUSTER_ID='other')),('metadata',dict(KAFKA_METADATA_LOG_DIR='/tmp'),[m],env)]:
 try:_validate_kafka_storage({'environment':env|mut,'volumes':ms},vol,{'kafka_env':current,'kafka_mounts':[(root,'ar140.lf3i61','volume',True)]})
 except DeploymentError as ex:print(name,'REJECTED',ex)
 else:raise AssertionError(name)
