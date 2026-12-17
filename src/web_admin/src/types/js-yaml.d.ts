declare module 'js-yaml' {
  export function load(source: string, options?: { maxDepth?: number }): unknown
  export function dump(value: unknown, options?: { lineWidth?: number }): string
}
