/**
 * 剪贴板工具（兼容微信内置浏览器与非安全上下文）。
 * navigator.clipboard 在部分微信版本 / 非 HTTPS 环境不可用，
 * 此处回退到隐藏 textarea + document.execCommand('copy')。
 */

/** 复制文本到剪贴板；成功返回 true，失败返回 false（由调用方提示用户手动长按复制）。 */
export async function copyText(text: string): Promise<boolean> {
  // 现代浏览器：优先使用异步 Clipboard API
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // 继续走回退
    }
  }

  // 回退：临时 textarea + execCommand
  try {
    const textarea = document.createElement('textarea')
    textarea.value = text
    // 移出可视区，避免 iOS 弹起键盘与页面跳动
    textarea.setAttribute('readonly', '')
    textarea.style.position = 'fixed'
    textarea.style.top = '-9999px'
    textarea.style.left = '-9999px'
    textarea.style.fontSize = '16px'
    document.body.appendChild(textarea)
    textarea.select()
    textarea.setSelectionRange(0, text.length)
    const ok = document.execCommand('copy')
    document.body.removeChild(textarea)
    return ok
  } catch {
    return false
  }
}
