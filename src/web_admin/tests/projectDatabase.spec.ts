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
  const db = await inspectMockDatabase(mockDatabaseFile('primary').buffer)
  expect(db.version).toBe('primary')
  expect(db.hash).toMatch(/^[a-f0-9]{64}$/)
  bindProjectDatabase('yunshan', db)
  expect(projectDatabase('yunshan', false)).toEqual(db)
  expect(projectDatabase('neighbor', false)).toBeUndefined()
  const invalid = mockDatabaseFile('primary')
  invalid[100] = 0
  await expect(inspectMockDatabase(invalid.buffer)).rejects.toThrow('只接受')
  expect(projectDatabase('yunshan', false)).toEqual(db)
})

it('passes only when the calculated DB hash matches the image fixture; absent data never fails', async () => {
  const primary = await inspectMockDatabase(mockDatabaseFile('primary').buffer)
  const alternate = await inspectMockDatabase(mockDatabaseFile('alternate').buffer)
  expect(databaseCheck(undefined, 'wind-hub:local').label).toBe('未导入')
  expect(databaseCheck(primary, '').label).toBe('待校核')
  expect(databaseCheck(primary, 'wind-hub:local').label).toBe('通过')
  expect(databaseCheck(alternate, 'wind-hub:local').label).toBe('不一致')
  expect(databaseCheck(alternate, 'wind-hub:alternate').label).toBe('通过')
})
