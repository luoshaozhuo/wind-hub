import grpc,sys,os,asyncio
from contracts import data_generator_pb2 as p,data_generator_pb2_grpc as g
async def main():
 async with grpc.aio.insecure_channel('localhost:53061') as channel:
  api=g.DataGeneratorServiceStub(channel)
  async def one(s):
   key,dev=s.split()
   r=await api.GetInputExecution(p.GetInputExecutionRequest(generation_id=sys.argv[1],request_id=key),metadata=(('authorization','Bearer '+os.environ['WIND_HUB_GENERATOR_GATEWAY_TOKEN']),),timeout=12)
   print("ACTUAL",key,dev,r.state,r.effective_step,sys.argv[1])
  batch=[]
  for s in sys.stdin:
   batch.append(one(s))
   if len(batch)==12:
    await asyncio.gather(*batch)
    batch=[]
  await asyncio.gather(*batch)
asyncio.run(main())
