/** 主机照片独立上传：只做完整性校验，不生成资产编码记录。 */
import { upload } from './http'
import type { HostPhoto, PhotographerRole } from './types'

export function uploadHostPhoto(params: {
  file: File | Blob
  room_id: number
  photographer_role: PhotographerRole
  photographer_name: string
  batch_id?: number
}): Promise<HostPhoto> {
  const form = new FormData()
  form.append('file', params.file, 'host.jpg')
  form.append('room_id', String(params.room_id))
  form.append('photographer_role', params.photographer_role)
  form.append('photographer_name', params.photographer_name)
  if (params.batch_id !== undefined && params.batch_id !== null) {
    form.append('batch_id', String(params.batch_id))
  }
  return upload<HostPhoto>('/api/v1/host-photos/upload', form)
}
