# 09 DCEMS 固定 Modbus 接口源代码核对证据

- 核对日期：2026-12-04
- 核对性质：只读源代码核对，未修改任何源代码文件
- 发布包 data.json：`/home/luosh/wind-hub/third_party/dc-ems/app/server/data.json`
  - sha256 = `45622fbd55da53e11085e7331e8ea70b5bc7f1eb3846be0f50b5fd6935e7c7b4`
  - 结构：edgeaddrset=49、syncdata=0、sysconfig=4（web/scadaHref、web/factoryName、web/listenPort、data/keepDays，**无** sync/redisCon）、devices=1（d10001，addrSet=1，serverId=1）、edgeServers=1（PLC1，MODBUSTCP，gateway-g1:15021）
- DCEMS 源代码：`/home/luosh/dc-ems`，HEAD = `95cd9128c0aeac2d170c9b894ce4523c9baf30d1`（2026-10-22）
- 上游原始终端表（对照基线）：dc-ems 仓库内 4 份 data.json 互为同态，sha256 = `7446deae616cf1842f3e...`
  - `/home/luosh/dc-ems/ems/dc-ems/app/data.json`
  - `/home/luosh/dc-ems/deploy/database/init/data.json`
  - `/home/luosh/dc-ems/release/dc-ems-deploy-1.1.4-cd03350/app/server/data.json`
  - `/home/luosh/dc-ems/release/dc-ems-deploy-1.1.4-583d5da/app/server/data.json`
- 编码实证（dc-ems 仓库内既有离线探针，本次复核其结果文件）：
  - `/home/luosh/dc-ems/ai_shared/reports/external_contract_audit_20261022/ContractProbe.java`
  - `.../encoding_results.txt`（13 项编码检查全 PASS）
  - 另见 `/home/luosh/dc-ems/README.md:196-212`（reg 语义表 + dataType×highBit 映射表）

## 0. 关键机制证据（后续各项引用）

| 机制 | 位置 | 证据 |
|---|---|---|
| 地址表达式 `slaveID.regid.addr.bit` 解析 | `server/dc-ems/.../entity/vo/data/ModbusAddr.java:34-46` | L34 注释 `// slaveID.regid.addr.bit`；L40-42 解析 slave/reg/addr，L43-45 可选 bit |
| reg 语义 0=coil, 1=discrete_input, 3=input, 4=holding | `.../core/edge/impl/DataGetterModbusImpl.java:135-178` | case 0→`BaseLocator.coilStatus`(L137)、case 1→`inputStatus`(L145)、case 3→`inputRegister*`(L150-155)、case 4→`holdingRegister*`(L159-170) |
| F/I/B 编码映射 | `DataGetterModbusImpl.java:192-240` | I→`FOUR_BYTE_INT_SIGNED`(L201-203 highBit=0)、B→`BINARY`(L218-220，忽略 highBit)、F→`FOUR_BYTE_FLOAT`(L228-230 highBit=0) |
| varPath→字段反射绑定（字段名=varPath） | `server/emslib/.../entity/AbstractValueObj.java:50-80,88-108` | `readFiledss` 以**字段名**为键建 set/get 缓存；`setData(attrName)` L95-97 名字无匹配即返回 false |
| 数据落库路径 | `.../ems/G.java:129-162` | `flusher.updateData` L144-148 `allObjs.get(device).setData(path,value)`，L150 无论绑定与否都写 `MemorySet.cedis`（纯 HashMap，`MemorySet.java:20`） |
| 控制写路径 | `DataGetterModbusImpl.java:56,138-141,161-171,267-293` | 仅 isCtrl 行注册进 `controls`（coil: L138-141；holding: L161-171）；`control()` L270-273 查不到键直接 false；reg=1（discrete input）不注册控制（L144-148） |
| 无硬编码寄存器地址 | dc-ems server 全源码 grep `415|1280|1281` | 零命中（地址完全数据驱动，权威= data.json 行 + 上述解释代码） |
| 字序实证 | `encoding_results.txt` | `F/highBit0 type=8 bytes=42F6E979`（123.456f，IEEE754=0x42F6E979 → 高字 0x42F6 在前）；`I/highBit0 type=5 bytes=11223344`（0x11223344 → 高字在前）。即 **highBit=0 ≡ 大端 32 位、高字在前**，与 Vendor 契约一致 |

## 1. 49 点名称一致性 — **FAIL**（47/49 一致，2 个名称漂移）

49 个 varPath 中 47 个与源码变量名精确一致（WindTurbo 字段名或 G.java 控制常量）。不一致 2 个：

| data.json edgeaddrset varPath | 源码变量名 | 证据 |
|---|---|---|
| `emsPowReact10` | `emsPowReact10Sec` | `server/emslib/.../WindTurbo.java:75`；data.json 自身 turbPoint 行 9 也用 `emsPowReact10Sec` |
| `emsPowReact60` | `emsPowReact60Sec` | `server/emslib/.../WindTurbo.java:79`；data.json 自身 turbPoint 行 10 也用 `emsPowReact60Sec` |

影响链（实证）：
- `AbstractValueObj.setData("emsPowReact10", v)` 查不到字段（L95-97 return false）→ `WindTurbo.emsPowReact10Sec` 永不被轮询更新；
- `G.flusher.updateData`（G.java:150）仍把值写入 cedis 键 `d10001_emsPowReact10`，但按 turbPoint 名读取的消费方（`StorageManager.initDeviceTables` L698-706 以 turbPoint varPath 组装 `data.d_<device>` 列与 cedis 键 `device_emsPowReact10Sec`）取到恒 null；
- 该漂移在上游 5 份 data.json 中同样存在（非本次拆分引入），属上游产品自身数据命名缺陷。

其余 47 个名称逐一定位见第 9 节逐点表。一侧多出/缺失变量名：除上表 2 例外无（data.json 无源码中不存在的其他 49 点名；源码 WindTurbo 另有大量内部/可选字段不属固定 49 点契约，不计）。

## 2. 地址与寄存器类型一致性 — **PASS**（含 4 行拆分改址，按设计执行）

- 源码中**不存在**原始终端地址表（grep 41501/41555/41569/41571/41575/12800/12808 于 server 源码零命中）。`ProfaceAddrSet`/`ModbusDataModel`（`core/proface/models/ModbusDataModel.java:87-95`）是三方接口（Proface HMI 侧）的 DB 驱动表，与固定 49 点接口无关，data.json 亦未播种 proface 表。
- 因此地址一致性核对基准 = data.json 行 → `ModbusAddr` 解析（ModbusAddr.java:35-46）→ `DataGetterModbusImpl` 构造 locator 的解释语义（L135-178）。49 行 `addr` 均为 `slave.reg.addr` 3 段式，slave=1、reg∈{0,1,4}，与解释代码一一对应：
  - 38 个数值点 reg=4（holding，读写区，与 F/I 2 寄存器宽度一致）；
  - 8 个状态点 reg=1（discrete input，只读位）；
  - 3 个控制点 reg=0（coil，读写位）。
- 与上游原始终端表逐点比对（第 9 节）：38 个测量点 41501-41553、8 个状态位 12800-12807、3 个线圈 12808-12810 地址与上游**完全一致**；4 个反馈点按拆分设计移址（emsReactPowerSet 41555→41569、emsActPowerSet 41557→41571、emsActPowerRead 41557→41573、emsReactPowerSetStatus 41561→41575），见第 5 节。
- 寄存器类型与 varPath 语义匹配：控制写点全部落可写区（coil/holding），只读测量/状态点落 holding(reg=4)/discrete_input(reg=1)；`align_dcems_seed.py:66-73` 亦独立校验 bit/数值区映射与 isCtrl 可写性（本 data.json 通过）。

## 3. 数据类型一致性 — **PASS**

- F=float32 2 寄存器、I=int32 2 寄存器、B=bool 1 位/寄存器：
  - `DataGetterModbusImpl.getModbusType`（L192-240）：F→`FOUR_BYTE_FLOAT`（L228-230）、I→`FOUR_BYTE_INT_SIGNED`（L201-203）、B→`BINARY`（L218-220）；reg=0/1 的 B 点不经 getModbusType，直接 `coilStatus`/`inputStatus` 位定位（L137/L145）。
  - 写路径同一 locator：holding 控制点用同一 `getModbusType(pp)` 构造写 locator（L166-171），`control()` → `master.setValue`（L280）；coil 控制写 FC05（探针 `frame("FC5 start offset12808" ... "01053208FF00")` PASS；FC16 写保持寄存器帧 `0110A255000204...` PASS，encoding_results.txt）。
- 与源码字段类型逐点匹配（第 9 节）：F 点 ↔ `Value<Double>`（38 个数值点中的 F 行），I 点 ↔ `Value<Integer>`（emsWorkMode L35、emsReactPowerSetStatus L159、emsReactPowerSetStatusWrite L499、emsActCtrlMode L168「主控开放点类型为int」），B 点 ↔ `Value<Boolean>`（L172-L203）。
- 解码转换链健全：modbus 库产出 Float/Integer/Boolean → `AbstractValueObj.setData` L99-101 经 `TypeFormater.parseObject(val, typeClass)`（`TypeFormater.java:62-99`，FLOAT/DOUBLE/INTEGER/BOOLEAN 分支）转换为字段类型。

## 4. 字序 highBit 核对 — **PASS**

- 语义判定：`getModbusType`（DataGetterModbusImpl.java:201-209、228-236）highBit=0 → `FOUR_BYTE_INT_SIGNED`/`FOUR_BYTE_FLOAT`（无交换）；highBit=1 → `*_SWAPPED`（字交换）；highBit=2 → 双交换/反转。
- 实证（`encoding_results.txt`，离线探针跑真实 modbus-1.0.2.jar）：
  - `F/highBit0` 123.456f → `42F6E979`：寄存器[0]=0x42F6（高字）、[1]=0xE979 → **大端 32 位、高字在前**；
  - `I/highBit0` 0x11223344 → `11223344`：高字在前。
- 结论：data.json 全部 38 个数值点 `highBit=0` 的语义 = 大端高字在前，与 Vendor Modbus 编码约定一致，与编码实现吻合。
- 附注（非缺陷）：11 个 B 点带 `highBit=1`，该字段对 B 路径无效（reg=0/1 不经 getModbusType；`getModbusType` B 分支 L218-220 忽略 highBit）；`align_dcems_seed.py:74` 只对非 bool 强制 highBit=0。另：上游原表数值点为 highBit=1（字交换），wind-hub 改 0 是与大端契约对齐的**有意变更**（上游 38 行与 wind-hub 的差异全部为 highBit 1→0）。

## 5. 重叠寄存器拆分 — **PASS**

上游原始终端表（4 份 data.json 同态）存在 3 组共用寄存器：

| 上游共用寄存器 | 共用 varPath（读写混用） |
|---|---|
| 1.4.41555 | `ctrlReActPow`(写) + `emsReactPowerSet`(读) |
| 1.4.41557 | `ctrlActPow`(写) + `emsActPowerSet`(读) + `emsActPowerRead`(读) |
| 1.4.41561 | `emsReactPowerSetStatusWrite`(写) + `emsReactPowerSetStatus`(读) |

当前发布包 data.json 已拆分为 41555-41575 区段 11 个互不重叠的 2 寄存器块（写块 41555-41566、反馈块 41567-41576），程序化复核：49 点展开 87 个寄存器单元（slave=1）零碰撞；bit/数值区映射、isCtrl 可写性、非 bool highBit=0 全部通过（复核脚本逻辑与 `deploy/align_dcems_seed.py:55-84` 的 `_contract` 校验一致）。

拆分后读写接线正确性（源代码侧）：
- 同一 varPath 的读与写取自**同一** EdgeAddrSet 行：读批量在 `initReadbatch` L134-179 对每行建 locator（含 isCtrl 行），写 locator 同 case 内以同一 `slaveId/offset/getModbusType(pp)` 构造（L158-171）→ 结构上不存在单 varPath 读写地址错位。
- 语义配对与业务读写一致：
  - `ctrlActPow`(41557, 写) ↔ `emsActPowerSet`(41571, 读设定) ↔ `emsActPowerRead`(41573, 读回读)：业务写 `power()`→`CTRL_ACTPOW`（ConfigLoader.java:562-566），业务读 emsActPowerSet（ActFun.java:586、ActPowerFun.java:218、ActInertiaFun.java:229,232）与 emsActPowerRead（WindTurbo.java:1746-1747 与 emsActPowerMaxSetFeedback 比对），与 pointName「（写）/设定/回读」对应；
  - `ctrlReActPow`(41555, 写) ↔ `emsReactPowerSet`(41569, 读)：写 `repower()`→`CTRL_REACTPOW`（ConfigLoader.java:568-572），读 ReactFun.java:226,240；
  - `emsReactPowerSetStatusWrite`(41561, 写) ↔ `emsReactPowerSetStatus`(41575, 读)：写 ReactFun.java:234-236（ctrlCommon），读 ReactFun.java:233。
- 上游共用寄存器的读点在拆分后改读反馈块（41569/41571/41573/41575），其"读到的是真反馈还是写回环"取决于对端（wind-hub G1 Gateway/DG）——DCEMS 源码侧无法验证，见第 8 节 BLOCKED 项。

## 6. 测量/控制/质量/单位语义 — **PASS**（2 个备注）

9 个 isCtrl 点均为真实控制写入路径（全部注册进 `DataGetterModbusImpl.controls`，见 L138-141（coil）/L161-171（holding），`control()` L267-293 → `master.setValue`）：

| isCtrl 点 | 写入口（源码证据） |
|---|---|
| ctrlStart (1.0.12808) | G.java:87 常量；ConfigLoader.java:550-554 `startMethod`→`EdgeManager.control(CTRL_START,true)` |
| ctrlStop (1.0.12809) | G.java:88；ConfigLoader.java:556-560 |
| ctrlReset (1.0.12810) | G.java:89（注释「未被引用 zzy20220728」——**无自动业务写入**，可经三方接口 `G.controlEvent`（G.java:247-287→controlWt:289-323）与 WEB 配置路由（Configure.java:513）手写；备注） |
| ctrlActPow (1.4.41557) | G.java:90；ConfigLoader.java:562-566 `powerMethod`；范围校验 G.java:296-303 |
| ctrlReActPow (1.4.41555) | G.java:91；ConfigLoader.java:568-572 `repowerMethod`；范围校验 G.java:304-313 |
| emsActPowerSetInertia (1.4.41559) | Global.java:40 `STRING_SETINERTIA`；ActInertiaFun.java:217 `ctrlCommon` 写 |
| emsReactPowerSetStatusWrite (1.4.41561) | ReactFun.java:234-236 `ctrlCommon` 写 |
| emsActPowerChangeRate (1.4.41563) | isCtrl 已注册 controls；**无自动业务写入**，可经三方/WEB 控制入口写；值变化事件 WindTurbo.java:909-915（备注） |
| emsActCtrlMode (1.4.41565) | Global.java:36 `STRING_ACTCTRLMODE`；ActFun.java:598、ActPowerFun.java:228、ActInertiaFun.java:219,226 写 |

测量点是读取路径：全部 49 点入读批量（initReadbatch L134-179），run() L331-354 → `dataFlusher.updateData`；isCtrl=null 的点不入 controls，`control()` 对其返回 false（L270-273），不能被误写。emsPowAct 等测量量进入 WindTurbo 字段与 cedis（G.java:144-151），被业务读取（如 EmsDispatcher.java:124、ActFun.java:586）。

质量位/故障状态语义正确：emsFaultState 等 8 点在 reg=1（discrete input，只读位），绑定 `Value<Boolean>` 并参与业务互锁——emsFaultState（WindTurbo.java:172，业务 L777/L933/L1298）、emsLocalOnOff（L176，业务 L742/L1113/L1186 远方就地互锁）、emsAutoLimitState/emsLocalLimitState/emsRemoteLimitState（L180/184/189，业务 L972/L1044/L1227/L1781 限功率互锁）、emsLocalActPowerEnableState（L198，业务 L1200）、emsReactCanCtrl（L203，业务 L728）。

单位语义：data.json 不带单位字段，单位在 turbPoint/emsPoint 表声明（如 kVar/kW），不涉编码，不作核对项。

## 7. 无 SCADA Redis 业务通道 — **PASS**

- data.json：`syncdata=[]`；sysconfig 4 行中无 `sync/redisCon`、无 `watch/heartRedisCon`。
- 启动路径不崩溃、不重建通道：
  - `ConfigLoader.loadSysConfig`（ConfigLoader.java:245-281）对每个配置项 `if (configMaps.get(...) != null)` 守卫（redis 两项在 L251-255），缺行只是不赋值，`ConfigInfo.scadaRedisCon/HeartRedisCon` 默认空串（ConfigInfo.java:24-25）。
  - `SyncManager.start`（SyncManager.java:43-51）：`"sync"` 实例检测 `StringUtil.isEmpty(G.CFG.getScadaRedisCon())` → `log.warn("SCADA REDIS 连接未配置")` + `return false`，**不**执行 `initRedis()`（L205-211）、不起读写线程（L61-81）；`"heart"` 实例同理（L48-51）。
  - `EmsApp.startManagers`（EmsApp.java:153-157）忽略 `start()` 返回值，异常也不会发生（无连接尝试）→ 不崩溃。
  - `loadSyncPoints`（ConfigLoader.java:237-243）读空 syncdata 表 → `G.SYNC_READ/SYNC_WRITE` 皆空（SyncManager.java:213-230 的 initPoints 也仅在 sync 通道启用时执行）。
- 业务数据通道核查：全 server 源码 `redismanager`/`RedisClient`/`RedisManager` 引用**仅** SyncManager.java:23-24,31-32 一处；`MemorySet.cedis` 是纯 `HashMap`（MemorySet.java:20，名字形似 redis 实为本地内存）；`ScadaRedisData` 仅为同步报文 DTO，随通道禁用而闲置。
- wind-hub 侧独立守卫一致：`deploy/align_dcems_seed.py:49-53` 显式拒绝任何 syncdata 行或 `sync/redisCon` sysconfig 行（本 data.json 通过）。

## 8. 风机数量可扩展性 — **PASS**（1 个拓扑备注）

- 点表与设备解耦：edgeaddrset 按 `set_id` 组织，`ConfigLoader.loadEdgePoints`（L672-701）按 `device.addrSet` 取共享 49 行（L680-681），devices 数组增删设备行**不**需要重定义 edgeaddrset（复用 set_id=1）。
- 实例按 deviceId 区分：`DataGetterModbusImpl` 读批量逐点登记 `pointsMap[index]={device,varPath}`（L71,134），run() L341-349 按 device 归属数据；控制键为 `device_varPath`（L56,139-141,162-171）；`EdgeManager.getters` 按 device 路由控制（EdgeManager.java:30-33,42-48）；`G.EDGE_POINTS` 键亦为 device_varPath（ConfigLoader.java:692-694）。多设备同服务器同批轮询互不串数据。
- slave 区分：slave 来自 addr 表达式（ModbusAddr.java:40-42），随 set_id 共享。
- 拓扑备注（非缺陷）：同一 set_id 的多设备共享 addr 中的 slave ID（=1），因此同 TCP 端点多 slave 扩展会同址复读；正确的扩展拓扑是每设备独立 EdgeServer（各自 gateway 端点、slave=1）或每 slave 独立 set_id。当前 wind-hub 播种即 1:1 绑定（devices[i].serverId=i+1，`align_dcems_seed.py:33-48` 强校验设备数=服务器数、端口唯一、serverId 顺序绑定），与该扩展方式一致。

## 9. 逐点核对表（49 行）

说明：addr 格式 `slave.reg.addr`（reg: 0=coil, 1=discrete_input, 3=input, 4=holding）；「上游 addr」= dc-ems 仓库原始终端表对照；源代码证据中 WindTurbo 行号指 `server/emslib/src/main/java/cn/hedpy/scada/emslib/entity/WindTurbo.java`；读写接线统一引用 `DataGetterModbusImpl.java` L135-178（读批量）/L138-171（控制注册），不再逐行重复。

| # | varPath | data.json addr | type | highBit | isCtrl | 上游 addr | 源代码证据（文件:行号） | 一致? |
|---|---|---|---|---|---|---|---|---|
| 1 | emsWorkMode | 1.4.41501 | I | 0 | - | 同 | WindTurbo.java:35 `Value<Integer>` | 是 |
| 2 | emsWinSpd | 1.4.41503 | F | 0 | - | 同 | WindTurbo.java:39 `Value<Double>` | 是 |
| 3 | emsWinSpdAvg10Sec | 1.4.41505 | F | 0 | - | 同 | WindTurbo.java:43 | 是 |
| 4 | emsWinSpdAvg60Sec | 1.4.41507 | F | 0 | - | 同 | WindTurbo.java:47 | 是 |
| 5 | emsPowAct | 1.4.41509 | F | 0 | - | 同 | WindTurbo.java:51；业务读 EmsDispatcher.java:124、ActFun.java:586 | 是 |
| 6 | emsPowActCvt | 1.4.41511 | F | 0 | - | 同 | WindTurbo.java:55 | 是 |
| 7 | emsPowActAvg10Sec | 1.4.41513 | F | 0 | - | 同 | WindTurbo.java:59 | 是 |
| 8 | emsPowActAvg60Sec | 1.4.41515 | F | 0 | - | 同 | WindTurbo.java:63 | 是 |
| 9 | emsPowReactCvt | 1.4.41517 | F | 0 | - | 同 | WindTurbo.java:67 | 是 |
| 10 | emsPowReact | 1.4.41519 | F | 0 | - | 同 | WindTurbo.java:71 | 是 |
| 11 | emsPowReact10 | 1.4.41521 | F | 0 | - | 同 | **无同名字段**；WindTurbo.java:75 为 `emsPowReact10Sec`（data.json turbPoint 行 9 亦为 emsPowReact10Sec） | **否（P2-1）** |
| 12 | emsPowReact60 | 1.4.41523 | F | 0 | - | 同 | **无同名字段**；WindTurbo.java:79 为 `emsPowReact60Sec`（turbPoint 行 10） | **否（P2-1）** |
| 13 | emsBladeAngle1 | 1.4.41525 | F | 0 | - | 同 | WindTurbo.java:83 | 是 |
| 14 | emsBladeAngle2 | 1.4.41527 | F | 0 | - | 同 | WindTurbo.java:88 | 是 |
| 15 | emsBladeAngle3 | 1.4.41529 | F | 0 | - | 同 | WindTurbo.java:93 | 是 |
| 16 | emsGenRotateSpd | 1.4.41531 | F | 0 | - | 同 | WindTurbo.java:97 | 是 |
| 17 | emsGenTorque | 1.4.41533 | F | 0 | - | 同 | WindTurbo.java:101 | 是 |
| 18 | emsMinBladeAngle | 1.4.41535 | F | 0 | - | 同 | WindTurbo.java:105 | 是 |
| 19 | emsOilTemp | 1.4.41537 | F | 0 | - | 同 | WindTurbo.java:109 | 是 |
| 20 | emsTotalEnergy | 1.4.41539 | F | 0 | - | 同 | WindTurbo.java:113 `ValueIncrement<Double>` | 是 |
| 21 | emsAutoLimitSetFeedback | 1.4.41541 | F | 0 | - | 同 | WindTurbo.java:117 | 是 |
| 22 | emsActPowerMaxSetFeedback | 1.4.41543 | F | 0 | - | 同 | WindTurbo.java:121；业务比对 WindTurbo.java:1746-1747 | 是 |
| 23 | emsReactPowerMaxSetFeedback | 1.4.41545 | F | 0 | - | 同 | WindTurbo.java:125 | 是 |
| 24 | emsGridPhaseCurrentA | 1.4.41547 | F | 0 | - | 同 | WindTurbo.java:129 | 是 |
| 25 | emsConvertVol | 1.4.41549 | F | 0 | - | 同 | WindTurbo.java:133 | 是 |
| 26 | emsCabinTemp | 1.4.41551 | F | 0 | - | 同 | WindTurbo.java:137 | 是 |
| 27 | emsEnvTemp | 1.4.41553 | F | 0 | - | 同 | WindTurbo.java:141 | 是 |
| 28 | emsReactPowerSet | 1.4.41569 | F | 0 | - | 1.4.41555（拆分） | WindTurbo.java:145 读；ReactFun.java:226,240 读用 | 是 |
| 29 | ctrlReActPow | 1.4.41555 | F | 0 | true | 同 | G.java:91 `CTRL_REACTPOW`；ConfigLoader.java:568-572 写；G.java:304-313 校验 | 是 |
| 30 | emsActPowerSet | 1.4.41571 | F | 0 | - | 1.4.41557（拆分） | WindTurbo.java:149 读；ActFun.java:586、ActPowerFun.java:218、ActInertiaFun.java:229,232 | 是 |
| 31 | ctrlActPow | 1.4.41557 | F | 0 | true | 同 | G.java:90 `CTRL_ACTPOW`；ConfigLoader.java:562-566 写；G.java:296-303 校验 | 是 |
| 32 | emsActPowerRead | 1.4.41573 | F | 0 | - | 1.4.41557（拆分） | WindTurbo.java:208 读；业务比对 WindTurbo.java:1746-1747 | 是 |
| 33 | emsActPowerSetInertia | 1.4.41559 | F | 0 | true | 同 | Global.java:40 `STRING_SETINERTIA`；ActInertiaFun.java:217 写；WindTurbo.java:153 | 是 |
| 34 | emsReactPowerSetStatus | 1.4.41575 | I | 0 | - | 1.4.41561（拆分） | WindTurbo.java:159 `Value<Integer>` 读；ReactFun.java:233 读用 | 是 |
| 35 | emsReactPowerSetStatusWrite | 1.4.41561 | I | 0 | true | 同 | WindTurbo.java:499；ReactFun.java:234-236 ctrlCommon 写 | 是 |
| 36 | emsActPowerChangeRate | 1.4.41563 | F | 0 | true | 同 | WindTurbo.java:163（变化事件 909-915）；写入口=三方 G.java:247-287/WEB Configure.java:513（无自动业务写，备注） | 是 |
| 37 | emsActCtrlMode | 1.4.41565 | I | 0 | true | 同 | Global.java:36 `STRING_ACTCTRLMODE`；ActFun.java:598、ActPowerFun.java:228、ActInertiaFun.java:219,226 写；WindTurbo.java:168（注释「主控开放点类型为int」） | 是 |
| 38 | inertiaLimitValue | 1.4.41567 | F | 0 | - | 同 | WindTurbo.java:485 读；业务 WindTurbo.java:1045-1046 | 是 |
| 39 | emsFaultState | 1.1.12800 | B | 1 | - | 同 | WindTurbo.java:172 `Value<Boolean>`；业务 777/933/1298 | 是 |
| 40 | emsLocalOnOff | 1.1.12801 | B | 1 | - | 同 | WindTurbo.java:176；业务 742/1113/1186 | 是 |
| 41 | emsAutoLimitState | 1.1.12802 | B | 1 | - | 同 | WindTurbo.java:180；业务 972/1044/1227/1781 | 是 |
| 42 | emsLocalLimitState | 1.1.12803 | B | 1 | - | 同 | WindTurbo.java:184；业务 972 | 是 |
| 43 | emsRemoteLimitState | 1.1.12804 | B | 1 | - | 同 | WindTurbo.java:189；业务 972 | 是 |
| 44 | emsLimitStop | 1.1.12805 | B | 1 | - | 同 | WindTurbo.java:194 | 是 |
| 45 | emsLocalActPowerEnableState | 1.1.12806 | B | 1 | - | 同 | WindTurbo.java:198；业务 1200 | 是 |
| 46 | emsReactCanCtrl | 1.1.12807 | B | 1 | - | 同 | WindTurbo.java:203；业务 728 | 是 |
| 47 | ctrlStart | 1.0.12808 | B | 1 | true | 同 | G.java:87；ConfigLoader.java:550-554 写 | 是 |
| 48 | ctrlStop | 1.0.12809 | B | 1 | true | 同 | G.java:88；ConfigLoader.java:556-560 写 | 是 |
| 49 | ctrlReset | 1.0.12810 | B | 1 | true | 同 | G.java:89（注释「未被引用」；写入口=三方/WEB，备注） | 是 |

行 28-34 的「上游 addr」为拆分改址行，其余 45 行地址与上游原始终端表一致（其中 38 个数值行 highBit 由上游 1 改 0，见第 4 节附注）。

## 10. 发现的不一致与缺陷

| 级别 | 编号 | 描述 | 证据 | 状态 |
|---|---|---|---|---|
| P2 | P2-1 | edgeaddrset varPath `emsPowReact10`/`emsPowReact60` 与源码变量名 `emsPowReact10Sec`/`emsPowReact60Sec` 不一致，导致两平均无功功率不进 WindTurbo 模型、`data.d_*` 历史列（turbPoint 名）恒 null；轮询值仅存于 cedis 键 `*_emsPowReact10/60`。上游 5 份 data.json 同病（非拆分引入） | WindTurbo.java:75,79；AbstractValueObj.java:95-97；G.java:144-151；StorageManager.java:698-706；data.json turbPoint 行 9/10 | OPEN（移交整改：改 edgeaddrset 两行 varPath 加 Sec 后缀，或建别名映射） |
| 备注 | N-1 | 11 个 B 行带 `highBit=1`，字段对 B 路径无效（不参与编码） | DataGetterModbusImpl.java:218-220、135-148 | 无影响 |
| 备注 | N-2 | `ctrlReset`、`emsActPowerChangeRate` 无自动业务写入方（G.java:89 注释「未被引用」；emsActPowerChangeRate 仅变化事件），须经三方接口/WEB 控制入口写；与 isCtrl=true 定义不冲突 | G.java:89；WindTurbo.java:909-915；Configure.java:513 | 无影响（语义备注） |
| 备注 | N-3 | 上游数值点 highBit=1（字交换）→ wind-hub highBit=0（大端高字在前）为有意契约对齐，不是回退 | encoding_results.txt；README.md:201-212 | 无影响 |

P1 级缺陷：**无**。

## 11. BLOCKED（无法从 DCEMS 源代码验证的项）

| 项 | 原因 | 移交 |
|---|---|---|
| B-1 拆分反馈块 41569/41571/41573/41575 的对端语义（PLC/G1 是否真实回读 41555/41557/41561 写入的设定值，读写不回环） | DCEMS 源码地址全部数据驱动，无对端寄存器语义；须由 wind-hub G1 Gateway/DG/真实 PLC 侧证据覆盖。`align_dcems_seed.py:116-132` 目前只把 `emsPowAct`（测量）与 `ctrlActPow`（控制）接到 G1 仿真映射，其余 47 点未接对端业务 | wind-hub G1 集成测试 / DG 契约测试 |
| B-2 真实 PLC/现场 Modbus 端到端数值核验 | 超出只读源码核对范围（硬件 NOT_RUN） | 硬件联调（local-qualification） |

## 12. 结论

- 8 项核对：1）名称一致性 **FAIL**（47/49，2 处 P2 名称漂移）；2）地址与寄存器类型 **PASS**；3）数据类型 **PASS**；4）字序 highBit **PASS**；5）重叠拆分 **PASS**；6）测量/控制/质量语义 **PASS**；7）无 SCADA Redis **PASS**；8）可扩展性 **PASS**。
- 唯一缺陷 P2-1（emsPowReact10/60 命名漂移）为上游继承的数据命名缺陷，不影响控制回路与 47/49 点数据链路；无 P1。
- 拆分后的 41555-41575 布局在 DCEMS 读写路径中接线正确、无地址错位；反馈寄存器的对端回读语义（B-1）移交 wind-hub G1 侧证据。
