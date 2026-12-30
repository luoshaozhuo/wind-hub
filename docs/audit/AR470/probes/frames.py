"""仅保留隔离仿真网关的工业协议 TCP 负载。"""
import socket,struct,time,sys
ports={1502,1503,1504,1505,1506,*range(15402,15411),15701,15702,15703,15704,*range(15020,15024),*range(15321,15326)}
sock=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3))
sock.settimeout(1)
sock.setsockopt(socket.SOL_SOCKET,35,1)
end=time.monotonic()+int(sys.argv[1])
print(time.time_ns(),time.monotonic_ns(),file=sys.stderr,flush=True)
print("ready",flush=True)
while time.monotonic()<end:
 try:p,anc,flags,addr=sock.recvmsg(65535,128)
 except TimeoutError:continue
 if len(p)<54 or p[12:14]!=b'\x08\x00' or p[23]!=6:continue
 i=14+(p[14]&15)*4
 a,b,seq=struct.unpack_from('>HHI',p,i)
 if a not in ports and b not in ports:continue
 data=p[i+(p[i+12]>>4)*4:]
 if data:
  sec,ns=struct.unpack("ll",next(c for l,k,c in anc if l==socket.SOL_SOCKET and k==35))
  print(sec*1000000000+ns,p[26:34].hex(),a,b,seq,data.hex())
print(time.time_ns(),time.monotonic_ns(),file=sys.stderr,flush=True)
