/**
 * 当前清点房间上下文（在“我的房间”→“清点页”→“无码登记/消息预览”间共享）。
 * 技术人员带 batch_id；店长使用当天日常自查批次。
 */
import { defineStore } from 'pinia'
import type { RoomType } from '@/api/types'

export interface RoomContext {
  room_id: number
  room_name: string
  room_type: RoomType
  floor: number | null
  /** 技术人员集中批次 id；店长为 null */
  batch_id: number | null
  /** 已提交时间（用于展示已提交状态与只读判断） */
  submitted_at: string | null
}

interface RoomState {
  current: RoomContext | null
}

export const useRoomContextStore = defineStore('roomContext', {
  state: (): RoomState => ({ current: null }),
  getters: {
    room: (s): RoomContext | null => s.current,
    isTechRoom: (s): boolean => s.current?.batch_id !== null && s.current?.batch_id !== undefined,
    isSubmitted: (s): boolean => !!s.current?.submitted_at,
  },
  actions: {
    setRoom(ctx: RoomContext) {
      this.current = { ...ctx }
    },
    setSubmitted(submittedAt: string | null) {
      if (this.current) this.current.submitted_at = submittedAt
    },
    clear() {
      this.current = null
    },
  },
})
