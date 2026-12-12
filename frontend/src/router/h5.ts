/** H5 路由（history base /h5/） */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useIdentityStore } from '@/stores/identity'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/welcome' },
  {
    path: '/welcome',
    name: 'Welcome',
    component: () => import('@/views/h5/Welcome.vue'),
    meta: { title: '欢迎' },
  },
  {
    path: '/tech',
    name: 'TechHome',
    component: () => import('@/views/h5/TechHome.vue'),
    meta: { title: '集中盘点', role: 'tech' },
  },
  {
    path: '/claims',
    name: 'ClaimRooms',
    component: () => import('@/views/h5/ClaimRooms.vue'),
    meta: { title: '认领房间', role: 'tech' },
  },
  {
    path: '/manager',
    name: 'ManagerHome',
    component: () => import('@/views/h5/ManagerHome.vue'),
    meta: { title: '我的房间', role: 'store_manager' },
  },
  {
    path: '/manager/rooms',
    name: 'ManagerRooms',
    component: () => import('@/views/h5/ManagerRooms.vue'),
    meta: { title: '选择负责房间', role: 'store_manager' },
  },
  {
    path: '/room',
    name: 'RoomInventory',
    component: () => import('@/views/h5/RoomInventory.vue'),
    meta: { title: '房间清点' },
  },
  {
    path: '/messages',
    name: 'MessagePreview',
    component: () => import('@/views/h5/MessagePreview.vue'),
    meta: { title: '群消息预览' },
  },
]

export const h5Router = createRouter({
  history: createWebHistory('/h5/'),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

h5Router.beforeEach((to) => {
  const identity = useIdentityStore()
  if (to.name === 'Welcome') return true
  if (!identity.isReady) return { name: 'Welcome' }
  const role = to.meta.role as string | undefined
  if (role && identity.role !== role) {
    return identity.role === 'tech' ? { name: 'TechHome' } : { name: 'ManagerHome' }
  }
  return true
})
