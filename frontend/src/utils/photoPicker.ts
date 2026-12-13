import { onBeforeUnmount, onMounted } from 'vue'

/** 相机返回时，有些浏览器先恢复焦点，再通知文件变化。每次打开只接收一次。 */
export function usePhotoPicker(accept: (file: File) => void) {
  let active: HTMLInputElement | null = null
  let consumed = new WeakSet<File>()
  let timer: number | undefined

  function receive(input: HTMLInputElement) {
    const file = input.files?.[0]
    if (!file || consumed.has(file)) return
    active = null
    consumed.add(file)
    accept(file)
  }
  function picked(event: Event) {
    receive(event.currentTarget as HTMLInputElement)
  }
  function open(input: HTMLInputElement | null) {
    if (!input) return
    active = input
    consumed = new WeakSet<File>()
    input.value = ''
    input.click()
  }
  function resumed() {
    if (!active || document.visibilityState === 'hidden') return
    window.clearTimeout(timer)
    timer = window.setTimeout(() => { if (active) receive(active) }, 250)
  }
  onMounted(() => {
    window.addEventListener('focus', resumed)
    document.addEventListener('visibilitychange', resumed)
  })
  onBeforeUnmount(() => {
    window.clearTimeout(timer)
    window.removeEventListener('focus', resumed)
    document.removeEventListener('visibilitychange', resumed)
  })
  return { open, picked }
}
