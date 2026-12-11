// @vitest-environment node
import { expect, it } from 'vitest'
import {
  bindProjectDatabase,
  databaseCheck,
  inspectMockDatabase,
  mockDatabaseFile,
  projectDatabase,
} from '../src/mocks/projectDatabase'

it('hashes the actual SQLite bytes and scopes the accepted version to one farm', async () => {
  expect(projectDatabase('yunshan', false)).toBeUndefined()
  const db = await inspectMockDatabase(mockDatabaseFile('v1').buffer)
  expect(db.version).toBe('v1')
  expect(db.hash).toMatch(/^[a-f0-9]{64}$/)
  bindProjectDatabase('yunshan', db)
  expect(projectDatabase('yunshan', false)).toEqual(db)
  expect(projectDatabase('neighbor', false)).toBeUndefined()
  const invalid = mockDatabaseFile('v1')
  invalid[100] = 0
  await expect(inspectMockDatabase(invalid.buffer)).rejects.toThrow('只接受')
  expect(projectDatabase('yunshan', false)).toEqual(db)
})

it('passes only when the calculated DB hash matches the image fixture; absent data never fails', async () => {
  const v1 = await inspectMockDatabase(mockDatabaseFile('v1').buffer)
  const v2 = await inspectMockDatabase(mockDatabaseFile('v2').buffer)
  expect(databaseCheck(undefined, 'wind-hub:0.1.0').label).toBe('未导入')
  expect(databaseCheck(v1, '').label).toBe('待校核')
  expect(databaseCheck(v1, 'wind-hub:0.1.0').label).toBe('通过')
  expect(databaseCheck(v2, 'wind-hub:0.1.0').label).toBe('不一致')
  expect(databaseCheck(v2, 'wind-hub:0.2.0-rc.1').label).toBe('通过')
})
