import Compressor from 'compressorjs'

/**
 * 拍照/相册图片本地压缩（见 architecture 5.2）。
 * - quality ≈ 0.8、maxWidth = 1600、mimeType = image/jpeg
 * - checkOrientation 默认 true：压缩前按 EXIF Orientation 摆正照片（解决手机倒置/侧拍）
 * - 不保留 EXIF（retainExif 默认 false），后端仍会做一次方向兜底
 * 压缩失败时回退为原图，保证现场不被压缩错误卡住。
 */
export function compressImage(file: File | Blob): Promise<File> {
  return preparePhoto(file, false)
}

export function preparePhoto(file: File | Blob, highDefinition = false): Promise<File> {
  const original = file instanceof File ? file : new File([file], 'photo.jpg', { type: file.type })
  return new Promise((resolve) => {
    let compressor: Compressor | undefined
    let done = false
    function finish(result: File) {
      if (done) return
      done = true
      window.clearTimeout(timer)
      resolve(result)
    }
    const timer = window.setTimeout(() => {
      finish(original)
      compressor?.abort()
    }, 8000)
    try {
      compressor = new Compressor(file, {
        quality: highDefinition ? 0.93 : 0.8,
        maxWidth: highDefinition ? 4096 : 1600,
        maxHeight: highDefinition ? 4096 : undefined,
        mimeType: 'image/jpeg',
        error: () => finish(original),
        success: result => finish(result.size ? result : original),
      })
    } catch {
      finish(original)
    }
  })
}

/** 读取文件为本地预览 URL（blob:），用于识别中/失败卡片展示 */
export function toLocalUrl(file: File | Blob): string {
  return URL.createObjectURL(file)
}

export function newPhotoRequestId(): string {
  // getRandomValues also works on company LAN HTTP origins.
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`
}
