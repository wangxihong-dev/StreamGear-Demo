/** 主机照片独立上传：保存高清图片和预览图。 */
import { del, upload } from './http'
import type { HostPhoto, PhotographerRole } from './types'

export function uploadHostPhoto(params: {
  request_id?: string
  file: File | Blob
  room_id: number
  photographer_role: PhotographerRole
  photographer_name: string
  batch_id?: number
}): Promise<HostPhoto> {
  const form = new FormData()
  if (params.request_id) form.append('request_id', params.request_id)
  form.append('file', params.file, 'host.jpg')
  form.append('room_id', String(params.room_id))
  form.append('photographer_role', params.photographer_role)
  form.append('photographer_name', params.photographer_name)
  if (params.batch_id !== undefined && params.batch_id !== null) {
    form.append('batch_id', String(params.batch_id))
  }
  return upload<HostPhoto>('/api/v1/host-photos/upload', form)
}

export function deleteHostPhoto(id: number, operatorName: string): Promise<unknown> {
  return del(`/api/v1/host-photos/${id}`, { operator_name: operatorName })
}
