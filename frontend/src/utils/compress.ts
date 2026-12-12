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
  return new Promise((resolve) => {
    // 非图片（理论上不会发生）直接返回
    if (file instanceof File && file.type && !file.type.startsWith('image/')) {
      resolve(file)
      return
    }
    // eslint-disable-next-line no-new
    new Compressor(file, {
      quality: highDefinition ? 0.93 : 0.8,
      maxWidth: highDefinition ? 4096 : 1600,
      maxHeight: highDefinition ? 4096 : undefined,
      mimeType: 'image/jpeg',
      // 兜底：压缩异常时退回原图，避免白屏/卡死
      error: () => {
        const fallback =
          file instanceof File
            ? file
            : new File([file], 'photo.jpg', { type: file.type || 'image/jpeg' })
        resolve(fallback)
      },
      success: (result: File) => {
        // compressor 成功回调返回的是处理后的 jpeg File
        const out = new File([result], 'tag.jpg', { type: 'image/jpeg' })
        resolve(out)
      },
    })
  })
}

/** 读取文件为本地预览 URL（blob:），用于识别中/失败卡片展示 */
export function toLocalUrl(file: File | Blob): string {
  return URL.createObjectURL(file)
}
