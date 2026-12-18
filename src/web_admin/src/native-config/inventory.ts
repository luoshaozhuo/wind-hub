import type { Database } from 'sql.js'
import ddl from './infrastructure.sql?raw'

export const kinds = { nats: 'NATS', kafka: 'Kafka', redis: 'Redis', tdengine: 'TDengine' }
export type Kind = keyof typeof kinds
export const ports: Record<Kind, number> = { nats: 4222, kafka: 9092, redis: 6379, tdengine: 6041 }
export type Server = { id: string; address: string; managed: boolean; farms: string[] }
export type Infrastructure = {
  id: string
  server: string
  kind: Kind
  port: number
  managed: boolean
  alias: string
}
export type Dependency = { id: string; kind: Kind; target: string; farm: string }
export type Inventory = {
  servers: Server[]
  instances: Infrastructure[]
  dependencies: Dependency[]
}
export type Change =
  | { op: 'server'; item: Server; edit: boolean }
  | { op: 'instance'; item: Infrastructure; edit: boolean }
  | { op: 'bind'; id: string; target: string }
  | { op: 'removeServer' | 'removeInstance'; id: string }

export function hasInventory(db: Database) {
  return !!db.exec("SELECT 1 FROM sqlite_schema WHERE name='inst_server' AND type='table'").length
}
export function readInventory(db: Database): Inventory | undefined {
  if (!hasInventory(db)) return
  const data = (sql: string) => db.exec(sql)[0]?.values ?? []
  const assignments = data('SELECT server_id,farm_id FROM inst_server_farm')
  const servers = data('SELECT id,address,managed FROM inst_server ORDER BY id').map(
    ([id, address, managed]) => ({
      id: String(id),
      address: String(address),
      managed: !!managed,
      farms: assignments.filter(([server]) => id === server).map(([, farm]) => String(farm)),
    }),
  )
  const instances = data(
    'SELECT id,server_id,kind,port,managed,alias FROM inst_infrastructure ORDER BY id',
  ).map(([id, server, kind, port, managed, alias]) => ({
    id: String(id),
    server: String(server),
    kind: kind as Kind,
    port: Number(port),
    managed: !!managed,
    alias: String(alias ?? ''),
  }))
  const dependencies = data(`WITH targets(source,id,kind,farm) AS (
 SELECT 'broker',broker_id,'nats',farm_id FROM serv_collector
 UNION SELECT 'broker',broker_id,'nats',farm_id FROM serv_sink
 UNION SELECT 'commander',id,'nats',farm_id FROM serv_commander
 UNION SELECT 'storage',storage_id,'tdengine',farm_id FROM serv_storage_farm
 UNION SELECT 'sink',i.id,i.target_type,s.farm_id FROM inst_sink i JOIN task_delivery t ON t.sink_id=i.id JOIN serv_sink s ON s.id=t.sink_service_id WHERE i.target_type IN ('redis','kafka')
 UNION SELECT 'sink',s.kafka_sink_id,'kafka',f.farm_id FROM serv_storage s JOIN serv_storage_farm f ON f.storage_id=s.id
 ) SELECT t.source||':'||t.id,t.kind,t.farm,d.infrastructure_id FROM targets t LEFT JOIN inst_dependency d ON
 (t.source='broker' AND t.id=d.broker_id) OR (t.source='commander' AND t.id=d.commander_id) OR (t.source='storage' AND t.id=d.storage_id) OR (t.source='sink' AND t.id=d.sink_id)
 WHERE t.id IS NOT NULL ORDER BY 1`).map(([id, kind, farm, target]) => ({
    id: String(id),
    kind: kind as Kind,
    farm: String(farm),
    target: String(target ?? ''),
  }))
  return { servers, instances, dependencies }
}
export function scopedInventory(all: Inventory | undefined, farm: string): Inventory {
  const servers = all?.servers.filter((s) => s.farms.includes(farm)) ?? []
  return {
    servers,
    instances: all?.instances.filter((i) => servers.some((s) => s.id === i.server)) ?? [],
    dependencies: all?.dependencies.filter((d) => d.farm === farm) ?? [],
  }
}
export function validAddress(address: string) {
  if (/^[\d.]+$/.test(address))
    return (
      address.split('.').length === 4 &&
      address.split('.').every((x) => /^(0|[1-9]\d{0,2})$/.test(x) && Number(x) < 256)
    )
  return (
    address.length <= 253 &&
    address.split('.').every((x) => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(x))
  )
}
export function changeInventory(db: Database, farm: string, change: Change) {
  if (!hasInventory(db)) db.run(ddl)
  const all = readInventory(db)!
  const { servers, instances, dependencies } = scopedInventory(all, farm)
  const server = (id: string) => servers.find((s) => s.id === id)
  const bound = (id: string) =>
    db.exec('SELECT infrastructure_id FROM inst_dependency')[0]?.values.some(([key]) => key === id)
  if ('item' in change && !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(change.item.id))
    throw Error('标识请使用小写字母、数字或连字符，最长 63 位。')
  switch (change.op) {
    case 'server': {
      const { id, address, managed } = change.item
      if (!validAddress(address)) throw Error('请输入有效的 IPv4 或主机名。')
      if (change.edit) {
        if (!server(id)) throw Error('服务器已变化。')
        if (server(id)!.address !== address)
          db.run('UPDATE inst_server SET address=? WHERE id=?', [address, id])
        if (!managed && instances.some((i) => i.server === id && i.managed))
          throw Error('请先解除随部署的基础设施。')
        db.run('UPDATE inst_server SET managed=? WHERE id=?', [+managed, id])
      } else {
        const existing = all.servers.find((s) => s.id === id)
        if (
          existing &&
          (existing.address !== address || existing.managed !== managed || server(id))
        )
          throw Error('服务器标识已使用，请核对地址和管理方式。')
        if (!existing) db.run('INSERT INTO inst_server VALUES(?,?,?)', [id, address, +managed])
        db.run('INSERT INTO inst_server_farm VALUES(?,?)', [id, farm])
      }
      break
    }
    case 'instance': {
      const { id, server: host, managed, kind, port, alias } = change.item
      if (!server(host) || (managed && !server(host)!.managed))
        throw Error('请选择有效的所属服务器，外部服务器只能登记独立服务。')
      if (alias && (!managed || !validAddress(alias))) throw Error('请核对容器连接名称。')
      if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('端口应为 1–65535。')
      if (change.edit) {
        if (!instances.some((i) => i.id === id) || bound(id))
          throw Error('实例已绑定，请先将依赖转移至其他实例。')
        db.run(
          'UPDATE inst_infrastructure SET server_id=?,kind=?,port=?,managed=?,alias=? WHERE id=?',
          [host, kind, port, +managed, alias || null, id],
        )
      } else
        db.run(
          'INSERT INTO inst_infrastructure(id,server_id,kind,port,managed,alias) VALUES(?,?,?,?,?,?)',
          [id, host, kind, port, +managed, alias || null],
        )
      break
    }
    case 'bind': {
      const dep = dependencies.find((d) => d.id === change.id)
      const dest = instances.find((i) => i.id === change.target)
      if (!dep || !dest || dep.kind !== dest.kind) throw Error('依赖类型与实例不匹配。')
      if (
        all.dependencies.some(
          (d) => d.id === dep.id && !server(dest.server)?.farms.includes(d.farm),
        )
      )
        throw Error('目标服务器必须同时关联所有引用该依赖的风场。')
      const [type, ...parts] = dep.id.split(':')
      const column = {
        broker: 'broker_id',
        sink: 'sink_id',
        storage: 'storage_id',
        commander: 'commander_id',
      }[type]
      if (!column) throw Error('未知的依赖类型。')
      db.run(`DELETE FROM inst_dependency WHERE ${column}=?`, [parts.join(':')])
      db.run(`INSERT INTO inst_dependency(infrastructure_id,${column}) VALUES(?,?)`, [
        dest.id,
        parts.join(':'),
      ])
      break
    }
    case 'removeInstance':
      if (!instances.some((i) => i.id === change.id) || bound(change.id))
        throw Error('实例已被引用或不存在，请先更换依赖。')
      db.run('DELETE FROM inst_infrastructure WHERE id=?', [change.id])
      break
    case 'removeServer': {
      const host = server(change.id)
      if (!host) throw Error('服务器已变化。')
      const related = instances.filter((i) => i.server === host.id)
      if (
        related.length &&
        (host.farms.length === 1 ||
          dependencies.some((d) => related.some((i) => i.id === d.target)))
      )
        throw Error('请先迁移关联的基础设施或服务依赖。')
      db.run('DELETE FROM inst_server_farm WHERE server_id=? AND farm_id=?', [host.id, farm])
      if (host.farms.length === 1) db.run('DELETE FROM inst_server WHERE id=?', [host.id])
    }
  }
}
export function clearServers(db: Database, farm: string) {
  if (!hasInventory(db)) return
  db.run(
    'CREATE TEMP TABLE old_servers AS SELECT server_id FROM inst_server_farm WHERE farm_id=?',
    [farm],
  )
  db.run('DELETE FROM inst_server_farm WHERE farm_id=?', [farm])
  db.run(`DELETE FROM old_servers WHERE server_id IN (SELECT server_id FROM inst_server_farm);
 DELETE FROM inst_infrastructure WHERE server_id IN old_servers;
 DELETE FROM inst_server WHERE id IN old_servers;`)
}
