declare module 'sql.js' {
  export type Value = number | string | Uint8Array | null
  class Database {
    constructor(bytes?: Uint8Array)
    run(sql: string, values?: Value[]): Database
    exec(sql: string): { columns: string[]; values: Value[][] }[]
    prepare(
      sql: string,
      params?: Value[],
    ): {
      run(values?: Value[]): boolean
      step(): boolean
      get(): Value[]
      getColumnNames(): string[]
      free(): void
    }
    export(): Uint8Array
    close(): void
  }
  export default function init(options: {
    locateFile(name: string): string
  }): Promise<{ Database: typeof Database }>
}
