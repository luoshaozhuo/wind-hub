import { onBeforeUnmount } from 'vue'
import { ElMessageBox, type ElMessageBoxOptions } from 'element-plus'

let confirming = false
export async function confirmAction(
  message: string,
  title: string,
  options: ElMessageBoxOptions = {},
) {
  if (confirming) throw 'cancel'
  const route = window.location.hash
  confirming = true
  try {
    const decision = ElMessageBox.confirm(message, title, {
      cancelButtonText: '取消',
      ...options,
      autofocus: false,
      closeOnClickModal: false,
      cancelButtonClass: 'wh-cancel-action',
    })
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>('.wh-cancel-action')?.focus({ preventScroll: true }),
    )
    await decision
    if (route !== window.location.hash) throw 'cancel'
  } finally {
    confirming = false
  }
}

const pending = new Set<() => string>()
let dialog: Promise<boolean> | undefined

export function confirmChange(title: string, description: string, action: string, cancel = '取消') {
  if (dialog) return Promise.resolve(false)
  dialog = confirmAction(description, title, {
    type: 'warning',
    confirmButtonText: action,
    cancelButtonText: cancel,
    autofocus: false,
    closeOnClickModal: false,
    distinguishCancelAndClose: true,
  })
    .then(
      () => true,
      () => false,
    )
    .finally(() => {
      dialog = undefined
    })
  return dialog
}
export function confirmLeave() {
  const fields = Array.from(pending, (read) => read()).filter(Boolean)
  return fields.length
    ? confirmChange(
        '放弃未保存的修改？',
        fields.join('、') + '的修改将丢失。',
        '放弃修改',
        '继续编辑',
      )
    : Promise.resolve(true)
}
export function useEditGuard(name: string, dirty: () => boolean) {
  const read = () => (dirty() ? name : '')
  pending.add(read)
  function unload(e: BeforeUnloadEvent) {
    if (!dirty()) return
    e.preventDefault()
    e.returnValue = true
  }
  window.addEventListener('beforeunload', unload)
  onBeforeUnmount(() => {
    pending.delete(read)
    window.removeEventListener('beforeunload', unload)
  })
  return async () =>
    !dirty() || (await confirmChange('放弃修改？', name + '的修改将丢失。', '放弃修改', '继续编辑'))
}
