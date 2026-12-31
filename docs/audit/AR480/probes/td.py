import os,taosws,sys
c=taosws.connect(host=os.environ['WIND_HUB_RECORD_TDENGINE'],port=6041,user=os.environ['WIND_HUB_TDENGINE_USER'],password=os.environ['TDENGINE_PASSWORD'])
db='wh_simulation_f1f604fc141a8b4c'
tables=[r[0] for r in c.query(f"select table_name from information_schema.ins_tables where db_name='{db}'")]
for tb in tables:
 for row in c.query(f'select cast(ts as bigint) from {db}.{tb}'):print(tb,*row)
c.close()
