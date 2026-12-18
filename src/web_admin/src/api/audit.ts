import type { EventInput, AuditResult } from '../domain/admin'
import { resource } from './resource'
import { feedback } from '../composables/feedback'
import { queryClient } from './queryClient'

function submit(body: unknown) {
  return resource<{ id: string }>('admin/audit', body)
    .then((result) => {
      void queryClient.invalidateQueries({ queryKey: ['admin', 'audit'] })
      return result.id
    })
    .catch(() => {
      feedback.warning('审计提交失败，请核对操作记录。')
      return undefined
    })
}
export const audit = {
  record(input: EventInput) {
    const { actor: _, ...event } = input
    return submit({ event })
  },
  async settle(pending: Promise<string | undefined>, result: AuditResult) {
    const id = await pending
    if (id) await submit({ id, result })
  },
}
