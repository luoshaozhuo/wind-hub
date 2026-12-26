import { rows, withDb, type Snapshot } from './database'
export async function evaluationOptions(file: Snapshot, farm: string) {
  return withDb(file, (db) => {
    const devices = rows(
      db,
      `SELECT d.id,d.name,d."group" AS grp,m.device_type AS type FROM ${file.version === '2.5.0' ? 'inst_device_view' : 'inst_device'} d LEFT JOIN dev_model m ON d.model_id=m.id WHERE d.farm_id=? ORDER BY d.id`,
      [farm],
    )
    const membership =
      file.version === '2.5.0'
        ? rows(
            db,
            'SELECT device_id AS id,device_group AS grp FROM dev_group_member WHERE farm_id=?',
            [farm],
          )
        : devices
    const groups = rows(
      db,
      'SELECT "group" AS id,description FROM dev_group WHERE farm_id=? ORDER BY "group"',
      [farm],
    )
    const deliveries = rows(
      db,
      `SELECT t.id FROM task_delivery t JOIN serv_collector c ON t.collector_id=c.id JOIN inst_sink s ON t.sink_id=s.id WHERE c.farm_id=? AND t.delivery_mode='reliable' AND t.data_level='business' AND s.target_type='kafka' ORDER BY t.id`,
      [farm],
    )
    return {
      inventory: devices.map((d) => ({
        id: String(d.id),
        name: String(d.name || d.id),
        type: String(d.type || 'other'),
        group: String(d.grp || ''),
      })),
      devices: devices.map((d) => String(d.id)),
      groups: groups.map((g) => ({
        id: String(g.id),
        label: String(g.description || g.id),
        members: membership.filter((d) => d.grp === g.id).map((d) => String(d.id)),
      })),
      deliveries: deliveries.map((d) => String(d.id)),
    }
  })
}
