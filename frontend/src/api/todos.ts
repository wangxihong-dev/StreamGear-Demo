/** 异常待办工作台接口（api-contract 19.1，F-21）【admin】 */
import { get } from './http'
import type { TodoType, TodosData } from './types'

/**
 * 19.1 待办聚合查询
 * - 不传 type：只返回各分类计数 counts，items 为空；
 * - 传 type：返回该类型 items 分页（counts 一并返回）。
 */
export function getTodos(params: {
  batch_id?: number
  type?: TodoType
  page?: number
  page_size?: number
}): Promise<TodosData> {
  return get<TodosData>(
    '/api/v1/admin/todos',
    params as Record<string, unknown>,
  )
}
