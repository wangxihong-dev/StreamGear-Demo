/**
 * 当前集中盘点批次（full_zone，技术人员）。
 * 店长 daily 批次后端懒创建，前端不持有。
 */
import { defineStore } from 'pinia'
import { createTodayFullZone, getCurrentBatch } from '@/api/batches'
import type { Batch } from '@/api/types'

interface BatchState {
  batch: Batch | null
  loading: boolean
  loaded: boolean
  /** 批次已结束（全局只读），可由 4230 事件置位 */
  closed: boolean
}

export const useCurrentBatchStore = defineStore('currentBatch', {
  state: (): BatchState => ({
    batch: null,
    loading: false,
    loaded: false,
    closed: false,
  }),
  getters: {
    batchId: (s): number | null => (s.batch ? s.batch.batch_id : null),
    isClosed: (s): boolean => s.closed || s.batch?.status === 'closed',
    hasBatch: (s): boolean => !!s.batch,
    batchDate: (s): string => s.batch?.batch_date ?? '',
  },
  actions: {
    /** 拉取当天集中盘点批次；不存在时 batch 为 null */
    async fetchCurrent(force = false) {
      if (this.loading) return
      if (this.loaded && !force) return
      this.loading = true
      try {
        this.batch = await getCurrentBatch('full_zone')
        this.closed = this.batch?.status === 'closed'
        this.loaded = true
      } finally {
        this.loading = false
      }
    },
    /** 幂等创建当天集中盘点批次 */
    async createToday(createdByName: string) {
      this.batch = await createTodayFullZone(createdByName)
      this.closed = false
      this.loaded = true
      return this.batch
    },
    /** 收到 4230 时全局置只读 */
    markClosed() {
      this.closed = true
      if (this.batch) this.batch.status = 'closed'
    },
    reset() {
      this.batch = null
      this.loaded = false
      this.closed = false
    },
  },
})
