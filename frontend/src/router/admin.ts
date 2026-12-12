/** PC 后台路由（history base /admin/） */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAdminAuthStore } from '@/stores/adminAuth'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'AdminLogin',
    component: () => import('@/views/admin/Login.vue'),
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: () => import('@/views/admin/Layout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/admin/Dashboard.vue'),
        meta: { title: '进度看板' },
      },
      {
        path: 'batches',
        name: 'Batches',
        component: () => import('@/views/admin/Batches.vue'),
        meta: { title: '批次管理' },
      },
      {
        path: 'todos',
        name: 'Todos',
        component: () => import('@/views/admin/Todos.vue'),
        meta: { title: '待办工作台' },
      },
      {
        path: 'records',
        name: 'Records',
        component: () => import('@/views/admin/Records.vue'),
        meta: { title: '记录总览' },
      },
      {
        path: 'rooms',
        name: 'Rooms',
        component: () => import('@/views/admin/Rooms.vue'),
        meta: { title: '房间管理' },
      },
      {
        path: 'rooms/:id',
        name: 'RoomDetail',
        component: () => import('@/views/admin/RoomDetail.vue'),
        meta: { title: '房间详情' },
      },
      {
        path: 'dict',
        name: 'Dict',
        component: () => import('@/views/admin/Dict.vue'),
        meta: { title: '资产类型字典' },
      },
      {
        path: 'exports',
        name: 'Exports',
        component: () => import('@/views/admin/Exports.vue'),
        meta: { title: '导出' },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

export const adminRouter = createRouter({
  history: createWebHistory('/admin/'),
  routes,
})

adminRouter.beforeEach((to) => {
  const auth = useAdminAuthStore()
  if (to.meta.public) return true
  if (!auth.isLoggedIn) return { name: 'AdminLogin' }
  return true
})
