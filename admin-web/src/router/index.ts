import { createRouter, createWebHistory } from 'vue-router'

import { PROFILE_KEY, TOKEN_KEY } from '@/api/http'
import AdminLayout from '@/layouts/AdminLayout.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/pages/Login.vue'),
    },
    {
      path: '/change-password',
      name: 'change-password',
      component: () => import('@/pages/ChangePassword.vue'),
      meta: { title: '修改密码' },
    },
    {
      path: '/',
      component: AdminLayout,
      redirect: '/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/pages/Dashboard.vue'),
          meta: { title: '工作台' },
        },
        {
          path: 'activities',
          name: 'activities',
          component: () => import('@/pages/Activities.vue'),
          meta: { title: '活动管理' },
        },
        {
          path: 'activities/new',
          name: 'activity-new',
          component: () => import('@/pages/ActivityEdit.vue'),
          meta: { title: '新建活动' },
        },
        {
          path: 'activities/:id',
          name: 'activity-detail',
          component: () => import('@/pages/ActivityEdit.vue'),
          meta: { title: '活动详情', readonly: true },
        },
        {
          path: 'activities/:id/edit',
          name: 'activity-edit',
          component: () => import('@/pages/ActivityEdit.vue'),
          meta: { title: '编辑活动' },
        },
        {
          path: 'registrations/report',
          name: 'registration-report',
          component: () => import('@/pages/RegistrationReport.vue'),
          meta: { title: '报名报表' },
        },
        {
          path: 'registrations',
          name: 'registrations',
          component: () => import('@/pages/Registrations.vue'),
          meta: { title: '报名管理' },
        },
        {
          path: 'checkins',
          name: 'checkins',
          component: () => import('@/pages/Checkins.vue'),
          meta: { title: '签到管理' },
        },
        {
          path: 'lotteries',
          name: 'lotteries',
          component: () => import('@/pages/Lottery.vue'),
          meta: { title: '抽签管理' },
        },
        {
          path: 'surveys',
          name: 'surveys',
          component: () => import('@/pages/Surveys.vue'),
          meta: { title: '问卷管理' },
        },
        {
          path: 'surveys/:id/edit',
          name: 'survey-edit',
          component: () => import('@/pages/SurveyEdit.vue'),
          meta: { title: '编辑问卷' },
        },
        {
          path: 'surveys/:id/stats',
          name: 'survey-stats',
          component: () => import('@/pages/SurveyStats.vue'),
          meta: { title: '问卷结果' },
        },
        {
          path: 'relays',
          name: 'relays',
          component: () => import('@/pages/Relays.vue'),
          meta: { title: '接龙管理' },
        },
        {
          path: 'divination',
          name: 'divination',
          component: () => import('@/pages/Divination.vue'),
          meta: { title: '算什么' },
        },
        {
          path: 'buzzer',
          name: 'buzzer',
          component: () => import('@/pages/Buzzer.vue'),
          meta: { title: '快抢答' },
        },
        {
          path: 'english',
          name: 'english',
          component: () => import('@/pages/English.vue'),
          meta: { title: '单向历' },
        },
        {
          path: 'thinking',
          name: 'thinking',
          component: () => import('@/pages/Thinking.vue'),
          meta: { title: '思维训练' },
        },
        {
          path: 'personality',
          name: 'personality',
          component: () => import('@/pages/Personality.vue'),
          meta: { title: '性格测试' },
        },
        {
          path: 'scripts',
          name: 'scripts',
          component: () => import('@/pages/Scripts.vue'),
          meta: { title: '剧本管理' },
        },
        {
          path: 'scripts/new',
          redirect: '/scripts',
        },
        {
          path: 'scripts/:id/edit',
          name: 'script-edit',
          component: () => import('@/pages/ScriptEdit.vue'),
          meta: { title: '编辑剧本' },
        },
        {
          path: 'scripts/:id',
          name: 'script-detail',
          component: () => import('@/pages/ScriptDetail.vue'),
          meta: { title: '剧本详情' },
        },
        {
          path: 'script-rooms',
          name: 'script-rooms',
          component: () => import('@/pages/ScriptRooms.vue'),
          meta: { title: '游戏记录' },
        },
        {
          path: 'content',
          name: 'content',
          component: () => import('@/pages/Content.vue'),
          meta: { title: '内容管理' },
        },
        {
          path: 'logs',
          name: 'logs',
          component: () => import('@/pages/OperationLogs.vue'),
          meta: { title: '操作日志' },
        },
        {
          path: 'users',
          name: 'users',
          component: () => import('@/pages/Users.vue'),
          meta: { title: '用户管理' },
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem(TOKEN_KEY)
  const isLogin = to.path === '/login'
  const isChangePassword = to.path === '/change-password'
  let mustChangePassword = false
  try {
    const raw = localStorage.getItem(PROFILE_KEY)
    const profile = raw ? JSON.parse(raw) : null
    mustChangePassword = Boolean(profile?.mustChangePassword)
  } catch {
    mustChangePassword = false
  }

  if (!isLogin && !token) return { path: '/login' }
  if (isLogin && token) {
    return { path: mustChangePassword ? '/change-password' : '/dashboard' }
  }
  if (token && mustChangePassword && !isChangePassword) {
    return { path: '/change-password' }
  }
  if (token && !mustChangePassword && isChangePassword) {
    return { path: '/dashboard' }
  }
  return true
})

export default router
