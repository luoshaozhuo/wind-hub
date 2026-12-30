"""Real SQLite + PhysicalEngine. Only the outer scheduler and history reader are fixture-managed."""
import asyncio,os,pytest
from data_generator.application.runtime import GenerationState
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.domain.model import GeneratorError
from tests.data_generator.models.test_input_archive import running
pytest_plugins=['tests.data_generator.models.conftest']
pytestmark=[pytest.mark.asyncio,pytest.mark.module,pytest.mark.reliability]
async def test_repeat_generation(running):
 rt,s=running
 v={"active_power_setpoint":12000.0}
 for i in range(12560):
  k=str(i)
  step=await rt.update_inputs('g','wtg','gateway',k,k.encode(),v)
  if i%10==9:
   rt._install_inputs(s,step);s.completed_step=step
 assert await rt.get_input_execution('g','gateway','9')==('APPLIED',1)
 old=s.current_step
 results=await asyncio.gather(*(rt.update_inputs('g','wtg','gateway','9',b'9',v) for i in range(40)))
 assert results==[1]*40 and not s.pending_inputs and s.current_step==old
 with pytest.raises(GeneratorError,match='different input'):
  await rt.update_inputs('g','wtg','gateway','9',b'different',{'active_power_setpoint':11000.0})
 assert await rt.get_input_execution('g','other','9')==('UNKNOWN',0)
 assert await rt.update_inputs('g','wtg','other','9',b'9',v)==old+1
 rt._install_inputs(s,old+1);s.completed_step=old+1
 assert await rt.get_input_execution('g','other','9')==('APPLIED',old+1)
 s.actual_state=s.desired_state='STOPPED'
 assert await rt.get_input_execution('g','gateway','9')==('APPLIED',1)
 with pytest.raises(GeneratorError,match='not active'):
  await rt.update_inputs('g','wtg','gateway','new',b'new',v)
 z=GenerationState('g2',s.scenario,s.bound_settings,actual_state='RUNNING',physical_engine=PhysicalEngine(s.scenario))
 rt.generations['g2']=z
 rt._tasks['g2']=rt._tasks['g']
 assert await rt.get_input_execution('g2','gateway','9')==('UNKNOWN',0)
 assert await rt.update_inputs('g2','wtg','gateway','9',b'9',v)==1
 assert len(z.pending_inputs)==1 and not s.pending_inputs
 print('hot',len(s.request_history),'archived',s.archive._db.execute('select count(*) from inputs').fetchone()[0],'steps',old)
 assert not os.listdir(s.bound_settings.root)
