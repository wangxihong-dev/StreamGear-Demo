/**
 * PC 后台全局业务错误处理器（注册到 http.ts）：
 * - 4095 批次非空：弹级联删除确认，勾选“连同记录与认领删除”后以 force=1 重试；
 * - 4096 同日期同类型批次已存在：弹窗提示并可“查看该批次”跳转。
 * 仅 PC 入口调用（H5 不注册）。
 */
import { h, ref } from 'vue'
import {
  ElCheckbox,
  ElMessage,
  ElMessageBox,
} from 'element-plus'
import {
  ErrorCode,
  type Batch,
  type BatchNotEmptyData,
} from '@/api/types'
import { setBusinessErrorHandler, type RetryFn } from '@/api/http'
import { adminRouter } from '@/router/admin'
import { BATCH_TYPE_LABEL } from '@/utils/format'

/** 4095 级联删除确认：勾选后 force=1 重试；取消返回 undefined（静默） */
async function handleBatchNotEmpty(
  err: { data: unknown; message: string },
  retry: RetryFn,
): Promise<unknown> {
  const data = err.data as BatchNotEmptyData | null
  const deviceCount = data?.device_count ?? 0
  const claimCount = data?.claim_count ?? 0
  const checked = ref(false)
  const messageVNode = h('div', null, [
    h(
      'p',
      { style: 'margin: 0 0 10px; line-height: 1.6' },
      `该批次有 ${deviceCount} 条记录、${claimCount} 个认领，无法直接删除。`,
    ),
    h(
      ElCheckbox,
      {
        modelValue: checked.value,
        'onUpdate:modelValue': (v: boolean | string | number) => {
          checked.value = v === true
        },
      },
      () => '连同记录与认领删除',
    ),
  ])
  try {
    await ElMessageBox({
      title: '级联删除确认',
      message: messageVNode,
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      // 未勾选时阻止关闭
      beforeClose: (action, _instance, done) => {
        if (action === 'confirm' && !checked.value) {
          ElMessage.warning('请先勾选“连同记录与认领删除”')
          return
        }
        done()
      },
    })
  } catch {
    return undefined // 用户取消
  }
  // 勾选确认：以 force=1 重试同一删除请求
  return await retry({ params: { force: 1 } })
}

/** 4096 批次已存在：弹窗提示并可跳转查看该批次 */
async function handleBatchExists(err: {
  data: unknown
}): Promise<unknown> {
  const batch = err.data as Batch | null
  const typeLabel = batch
    ? BATCH_TYPE_LABEL[batch.batch_type]
    : '批次'
  try {
    await ElMessageBox({
      title: '批次已存在',
      message: `该日期的${typeLabel}批次已存在（${batch?.batch_name ?? ''}）。`,
      type: 'info',
      confirmButtonText: '查看该批次',
      cancelButtonText: '关闭',
    })
    if (batch) {
      adminRouter.push({
        path: '/dashboard',
        query: { batch_id: String(batch.batch_id) },
      })
    }
  } catch {
    // 用户选择关闭
  }
  return undefined
}

/** 注册 PC 后台全局业务错误处理器（在 main-admin 中调用） */
export function setupAdminErrorHandler(): void {
  setBusinessErrorHandler(async (err, retry) => {
    if (err.code === ErrorCode.BATCH_NOT_EMPTY) {
      return await handleBatchNotEmpty(err, retry)
    }
    if (err.code === ErrorCode.BATCH_EXISTS) {
      return await handleBatchExists(err)
    }
    return undefined
  })
}
