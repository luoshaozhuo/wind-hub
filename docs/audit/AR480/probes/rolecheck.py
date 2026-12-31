from tests.support.qualification_stack import world_for
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as cfg
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from industrial_gateway.main import _validate_tokens
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from pathlib import Path
import tempfile,secrets,os
with tempfile.TemporaryDirectory() as tmp:
 db=world_for(Path(tmp),'common')/'configuration.sqlite3'
 for n in (2,1):
  name='gateway-g'+str(n)
  r=ConfigurationReader(db).get_runtime_config(cfg.SERVICE_GATEWAY,name)
  conf=build_gateway_runtime(CurrentRuntimeConfig(config_hash=r.config_hash,config=r))
  roles=[c.caller_id for c in conf.service.security.callers]
  print(name,roles,r.config_hash,len(conf.servers),flush=True)
  for peer in ['CLI','SINK','GENERATOR']:
   k='WIND_HUB_GATEWAY_'+peer+'_TOKEN'
   if peer=='GENERATOR' and n==1:os.environ.pop(k,None)
   else:os.environ[k]=secrets.token_hex(32)
  _validate_tokens(GatewayRuntime(conf))
  assert roles==['cli','sink']+(['generator'] if n==2 else [])
