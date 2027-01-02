<script setup lang="ts">
import {
  ArrowDown,
  Calendar,
  CircleCheck,
  Collection,
  DataBoard,
  DocumentChecked,
  Lightning,
  Link,
  MagicStick,
  Memo,
  Notebook,
  Picture,
  Reading,
  Star,
  Tickets,
  Trophy,
  UserFilled,
  Van,
} from '@element-plus/icons-vue'
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const activeMenu = computed(() => {
  if (route.path.startsWith('/activities')) return '/activities'
  if (route.path.startsWith('/registrations')) return '/registrations'
  if (route.path.startsWith('/scripts')) return '/scripts'
  if (route.path.startsWith('/script-rooms')) return '/script-rooms'
  if (route.path.startsWith('/surveys')) return '/surveys'
  return route.path
})

const canManageUsers = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('user:list')
})

const canManageLottery = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('lottery:manage')
})

const canManageRelays = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('relay:manage')
})

const canViewSurveys = computed(() => {
  const permissions = auth.admin?.permissions || []
  return (
    permissions.includes('*') ||
    permissions.includes('survey:list') ||
    permissions.includes('survey:manage')
  )
})

const canManageDivination = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('divination:manage')
})

const canManageBuzzer = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('buzzer:manage')
})

const canManageEnglish = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('english:manage')
})

const canManageThinking = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('thinking:manage')
})

const canManagePersonality = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('personality:manage')
})

const canManageContent = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('content:manage')
})

const canViewScripts = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('script:list')
})

const canViewScriptRooms = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('script:room:list')
})

const canViewLogs = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('system:log')
})

const adminName = computed(() => auth.admin?.realName || auth.admin?.username || '管理员')

onMounted(() => {
  auth.refreshProfile().catch(() => {})
})

function handleCommand(command: string) {
  if (command === 'logout') {
    auth.logout()
    router.push('/login')
  }
}
</script>

<template>
  <el-container class="layout">
    <el-aside width="220px" class="aside">
      <div class="logo">活动报名后台</div>
      <el-menu :default-active="activeMenu" router class="menu">
        <el-menu-item index="/dashboard">
          <el-icon><DataBoard /></el-icon>
          <span>工作台</span>
        </el-menu-item>
        <el-menu-item index="/activities">
          <el-icon><Calendar /></el-icon>
          <span>活动管理</span>
        </el-menu-item>
        <el-menu-item index="/registrations">
          <el-icon><Tickets /></el-icon>
          <span>报名管理</span>
        </el-menu-item>
        <el-menu-item index="/checkins">
          <el-icon><CircleCheck /></el-icon>
          <span>签到管理</span>
        </el-menu-item>
        <el-menu-item v-if="canManageLottery" index="/lotteries">
          <el-icon><Trophy /></el-icon>
          <span>抽签管理</span>
        </el-menu-item>
        <el-menu-item v-if="canViewScripts" index="/scripts">
          <el-icon><Reading /></el-icon>
          <span>剧本管理</span>
        </el-menu-item>
        <el-menu-item v-if="canViewScriptRooms" index="/script-rooms">
          <el-icon><Notebook /></el-icon>
          <span>游戏记录</span>
        </el-menu-item>
        <el-menu-item v-if="canViewSurveys" index="/surveys">
          <el-icon><DocumentChecked /></el-icon>
          <span>问卷管理</span>
        </el-menu-item>
        <el-menu-item v-if="canManageRelays" index="/relays">
          <el-icon><Link /></el-icon>
          <span>接龙管理</span>
        </el-menu-item>
        <el-menu-item v-if="canManageDivination" index="/divination">
          <el-icon><Star /></el-icon>
          <span>算什么</span>
        </el-menu-item>
        <el-menu-item v-if="canManageBuzzer" index="/buzzer">
          <el-icon><Lightning /></el-icon>
          <span>快抢答</span>
        </el-menu-item>
        <el-menu-item v-if="canManageEnglish" index="/english">
          <el-icon><Collection /></el-icon>
          <span>单向历</span>
        </el-menu-item>
        <el-menu-item v-if="canManageThinking" index="/thinking">
          <el-icon><Van /></el-icon>
          <span>思维训练</span>
        </el-menu-item>
        <el-menu-item v-if="canManagePersonality" index="/personality">
          <el-icon><MagicStick /></el-icon>
          <span>性格测试</span>
        </el-menu-item>
        <el-menu-item v-if="canManageContent" index="/content">
          <el-icon><Picture /></el-icon>
          <span>内容管理</span>
        </el-menu-item>
        <el-menu-item v-if="canViewLogs" index="/logs">
          <el-icon><Memo /></el-icon>
          <span>操作日志</span>
        </el-menu-item>
        <el-menu-item v-if="canManageUsers" index="/users">
          <el-icon><UserFilled /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="page-title">{{ route.meta.title || '' }}</div>
        <el-dropdown @command="handleCommand">
          <span class="admin-name">
            {{ adminName }}
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.layout {
  height: 100vh;
}
.aside {
  background: #1f2d3d;
  color: #fff;
}
.logo {
  height: 60px;
  line-height: 60px;
  text-align: center;
  font-size: 18px;
  font-weight: 600;
  color: #fff;
}
.menu {
  border-right: none;
  background: transparent;
}
.menu :deep(.el-menu-item) {
  color: #c0c4cc;
}
.menu :deep(.el-menu-item.is-active) {
  color: #fff;
  background: #409eff;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}
.page-title {
  font-size: 18px;
  font-weight: 600;
}
.admin-name {
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #303133;
}
.main {
  background: #f5f7fa;
}
</style>
