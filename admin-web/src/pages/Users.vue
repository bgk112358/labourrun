<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  addBlacklist,
  createAdmin,
  getAdmins,
  getBlacklist,
  getUserDetail,
  getUsers,
  removeBlacklist,
  resetAdminPassword,
  setAdminStatus,
  updateAdminRoles,
} from '@/api/admin'
import type {
  AdminAccount,
  AdminUserDetail,
  AdminUserItem,
  AdminUserRegistration,
  BlacklistEntry,
} from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const isSuperAdmin = computed(() => (auth.admin?.permissions || []).includes('*'))

const activeTab = ref('users')
const loading = ref(false)
const users = ref<AdminUserItem[]>([])
const total = ref(0)
const userFilters = reactive({
  keyword: '',
  phone: '',
  realName: '',
  duplicatePhone: false,
  duplicateName: false,
  blacklisted: false,
  page: 1,
  pageSize: 20,
})

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<AdminUserDetail | null>(null)
const registrationKeyword = ref('')

const filteredRegistrations = computed<AdminUserRegistration[]>(() => {
  const items = detail.value?.registrations || []
  const token = registrationKeyword.value.trim().toLowerCase()
  if (!token) return items
  return items.filter((item) =>
    [
      item.registrationNo,
      item.displayName,
      item.displayPhone,
      item.activityTitle,
      item.sessionName,
      item.statusText,
    ].some((value) => (value || '').toLowerCase().includes(token)),
  )
})

const blacklistLoading = ref(false)
const blacklist = ref<BlacklistEntry[]>([])
const blacklistTotal = ref(0)
const blacklistFilters = reactive({
  type: '',
  keyword: '',
  page: 1,
  pageSize: 20,
})

const dialogVisible = ref(false)
const dialogSaving = ref(false)
const blacklistForm = reactive({
  type: 'phone',
  value: '',
  reason: '',
})

const dialogTitle = computed(() => (blacklistForm.type === 'phone' ? '加入手机号黑名单' : '加入姓名黑名单'))

const adminsLoading = ref(false)
const admins = ref<AdminAccount[]>([])
const roleDialogVisible = ref(false)
const roleSaving = ref(false)
const editingAdmin = ref<AdminAccount | null>(null)
const selectedRoleCodes = ref<string[]>([])
const createDialogVisible = ref(false)
const createSaving = ref(false)
const createForm = reactive({
  username: '',
  realName: '',
  phone: '',
  password: '',
  confirmPassword: '',
  roleCodes: [] as string[],
})
const roleText: Record<string, string> = {
  super_admin: '超级管理员',
  activity_admin: '活动管理员',
  project_admin: '项目管理员',
  auditor: '审核员',
  checkin_staff: '签到员',
  finance: '财务',
  content_admin: '内容管理员'
}

function firstPhone(row: AdminUserItem) {
  return row.phones[0] || row.phone || ''
}

function firstName(row: AdminUserItem) {
  return row.names[0] || row.realName || ''
}

function typeText(type: string) {
  return type === 'phone' ? '手机号' : '姓名'
}

function typeTag(type: string) {
  return type === 'phone' ? 'warning' : 'danger'
}

function statusType(status: string) {
  if (status === 'approved' || status === 'checked_in') return 'success'
  if (status === 'pending' || status === 'waitlisted' || status === 'pending_payment') return 'warning'
  if (status === 'rejected' || status === 'cancelled' || status === 'lost') return 'danger'
  return 'info'
}

async function loadUsers() {
  loading.value = true
  try {
    const data = await getUsers({
      page: userFilters.page,
      pageSize: userFilters.pageSize,
      keyword: userFilters.keyword || undefined,
      phone: userFilters.phone || undefined,
      realName: userFilters.realName || undefined,
      duplicatePhone: userFilters.duplicatePhone || undefined,
      duplicateName: userFilters.duplicateName || undefined,
      blacklisted: userFilters.blacklisted || undefined,
    })
    users.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function searchUsers() {
  userFilters.page = 1
  loadUsers()
}

function resetUsers() {
  Object.assign(userFilters, {
    keyword: '',
    phone: '',
    realName: '',
    duplicatePhone: false,
    duplicateName: false,
    blacklisted: false,
    page: 1,
  })
  loadUsers()
}

async function openDetail(row: AdminUserItem) {
  detailVisible.value = true
  detailLoading.value = true
  registrationKeyword.value = ''
  try {
    detail.value = await getUserDetail(row.id)
  } finally {
    detailLoading.value = false
  }
}

function goUserRegistrations() {
  if (!detail.value) return
  router.push({ name: 'registrations', query: { userId: detail.value.id } })
}

function goRegistration(row: AdminUserRegistration) {
  if (!detail.value) return
  router.push({
    name: 'registrations',
    query: { userId: detail.value.id, registrationId: row.id },
  })
}

async function loadBlacklist() {
  blacklistLoading.value = true
  try {
    const data = await getBlacklist({
      page: blacklistFilters.page,
      pageSize: blacklistFilters.pageSize,
      type: blacklistFilters.type || undefined,
      keyword: blacklistFilters.keyword || undefined,
    })
    blacklist.value = data.list
    blacklistTotal.value = data.total
  } finally {
    blacklistLoading.value = false
  }
}

function searchBlacklist() {
  blacklistFilters.page = 1
  loadBlacklist()
}

function resetBlacklist() {
  blacklistFilters.type = ''
  blacklistFilters.keyword = ''
  blacklistFilters.page = 1
  loadBlacklist()
}

function openAddDialog(type: 'phone' | 'name', value = '') {
  blacklistForm.type = type
  blacklistForm.value = value
  blacklistForm.reason = ''
  dialogVisible.value = true
}

function addPhoneForUser(row: AdminUserItem) {
  const value = firstPhone(row)
  if (!value) {
    ElMessage.warning('该用户没有可用手机号')
    return
  }
  openAddDialog('phone', value)
}

function addNameForUser(row: AdminUserItem) {
  const value = firstName(row)
  if (!value) {
    ElMessage.warning('该用户没有可用姓名')
    return
  }
  openAddDialog('name', value)
}

async function saveBlacklist() {
  if (!blacklistForm.value.trim()) {
    ElMessage.warning(blacklistForm.type === 'phone' ? '请输入手机号' : '请输入姓名')
    return
  }
  dialogSaving.value = true
  try {
    await addBlacklist({
      type: blacklistForm.type,
      value: blacklistForm.value.trim(),
      reason: blacklistForm.reason.trim() || undefined,
    })
    ElMessage.success('已加入黑名单')
    dialogVisible.value = false
    await Promise.all([loadBlacklist(), loadUsers()])
  } finally {
    dialogSaving.value = false
  }
}

async function removeEntry(row: BlacklistEntry) {
  try {
    await ElMessageBox.confirm(
      `确认将${typeText(row.type)}“${row.value}”移出黑名单？`,
      '移出黑名单',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await removeBlacklist(row.id)
  ElMessage.success('已移出黑名单')
  await Promise.all([loadBlacklist(), loadUsers()])
}

async function loadAdmins() {
  if (!isSuperAdmin.value) return
  adminsLoading.value = true
  try {
    admins.value = await getAdmins()
  } finally {
    adminsLoading.value = false
  }
}

function openCreateDialog() {
  Object.assign(createForm, {
    username: '',
    realName: '',
    phone: '',
    password: '',
    confirmPassword: '',
    roleCodes: [],
  })
  createDialogVisible.value = true
}

async function saveNewAdmin() {
  if (!/^[a-zA-Z0-9_]{3,50}$/.test(createForm.username)) {
    ElMessage.warning('账号需为 3-50 位字母、数字或下划线')
    return
  }
  if (!createForm.password || createForm.password.length < 8) {
    ElMessage.warning('初始密码至少 8 位')
    return
  }
  if (createForm.password !== createForm.confirmPassword) {
    ElMessage.warning('两次输入的密码不一致')
    return
  }
  if (!createForm.roleCodes.length) {
    ElMessage.warning('请至少选择一个管理员角色')
    return
  }
  createSaving.value = true
  try {
    await createAdmin({
      username: createForm.username.trim(),
      realName: createForm.realName.trim() || null,
      phone: createForm.phone.trim() || null,
      password: createForm.password,
      roleCodes: createForm.roleCodes,
    })
    ElMessage.success('管理员账号已创建')
    createDialogVisible.value = false
    await loadAdmins()
  } finally {
    createSaving.value = false
  }
}

function openRoleDialog(admin: AdminAccount) {
  editingAdmin.value = admin
  selectedRoleCodes.value = admin.roleCodes.filter((code) =>
    ['activity_admin', 'project_admin'].includes(code),
  )
  roleDialogVisible.value = true
}

async function saveRoles() {
  if (!editingAdmin.value) return
  roleSaving.value = true
  try {
    await updateAdminRoles(editingAdmin.value.id, selectedRoleCodes.value)
    ElMessage.success('角色已更新')
    roleDialogVisible.value = false
    await loadAdmins()
  } finally {
    roleSaving.value = false
  }
}


async function toggleAdminStatus(row: AdminAccount) {
  const nextStatus = row.status === 'normal' ? 'disabled' : 'normal'
  try {
    await ElMessageBox.confirm(
      `确认${nextStatus === 'disabled' ? '禁用' : '启用'}管理员「${row.username}」？`,
      nextStatus === 'disabled' ? '禁用管理员' : '启用管理员',
      { type: 'warning' },
    )
  } catch {
    return
  }
  await setAdminStatus(row.id, nextStatus)
  ElMessage.success(nextStatus === 'disabled' ? '已禁用' : '已启用')
  await loadAdmins()
}

async function resetPassword(row: AdminAccount) {
  const result = await ElMessageBox.prompt(
    '请输入新的初始密码，至少 8 位；对方下次登录必须修改密码。',
    `重置 ${row.username} 的密码`,
    {
      inputType: 'password',
      inputValidator: (value) => {
        if (!value || value.length < 8) return '密码至少 8 位'
        if (value.length > 32) return '密码不能超过 32 位'
        return true
      },
    },
  ).catch(() => null)
  if (!result) return
  await resetAdminPassword(row.id, result.value)
  ElMessage.success('密码已重置，该管理员下次登录需修改初始密码')
  await loadAdmins()
}

function handleTabChange(name: string | number) {
  if (name === 'blacklist' && !blacklist.value.length) loadBlacklist()
  if (name === 'admins') loadAdmins()
}

onMounted(() => {
  loadUsers()
  loadBlacklist()
  loadAdmins()
})
</script>

<template>
  <div class="users-page">
  <el-card shadow="never" class="users-card">
    <el-tabs v-model="activeTab" @tab-change="handleTabChange">
      <el-tab-pane label="注册用户" name="users">
        <div class="panel">
        <el-form inline class="filters">
          <el-form-item label="关键词">
            <el-input
              v-model="userFilters.keyword"
              clearable
              placeholder="姓名/手机号/昵称/会员号/OpenID"
              style="width: 220px"
              @keyup.enter="searchUsers"
            />
          </el-form-item>
          <el-form-item label="手机号">
            <el-input v-model="userFilters.phone" clearable placeholder="手机号" style="width: 150px" @keyup.enter="searchUsers" />
          </el-form-item>
          <el-form-item label="姓名">
            <el-input v-model="userFilters.realName" clearable placeholder="姓名" style="width: 130px" @keyup.enter="searchUsers" />
          </el-form-item>
          <el-form-item>
            <el-checkbox v-model="userFilters.duplicatePhone">重复手机号</el-checkbox>
            <el-checkbox v-model="userFilters.duplicateName">重复姓名</el-checkbox>
            <el-checkbox v-model="userFilters.blacklisted">仅看黑名单</el-checkbox>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="searchUsers">查询</el-button>
            <el-button @click="resetUsers">重置</el-button>
          </el-form-item>
        </el-form>

        <div class="table-body">
        <el-table v-loading="loading" :data="users" stripe height="100%">
          <el-table-column label="姓名" min-width="130" class-name="nowrap-cell">
            <template #default="{ row }">{{ row.realName || row.nickname || '-' }}</template>
          </el-table-column>
          <el-table-column label="用户标识" width="110">
            <template #default="{ row }">
              <code class="openid-mask">{{ row.openidMask || '-' }}</code>
            </template>
          </el-table-column>
          <el-table-column label="手机号" min-width="130">
            <template #default="{ row }">
              <span>{{ row.phones.join(' / ') || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="memberNo" label="会员号" width="95" />
          <el-table-column prop="registrationCount" label="报名次数" width="78" />
          <el-table-column label="最近报名" min-width="145">
            <template #default="{ row }">{{ formatDateTime(row.latestRegistrationAt) || '-' }}</template>
          </el-table-column>
          <el-table-column label="黑名单" width="78">
            <template #default="{ row }">
              <el-tag :type="row.blacklisted ? 'danger' : 'success'" size="small">
                {{ row.blacklisted ? '已拉黑' : '正常' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="240" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openDetail(row)">详情</el-button>
              <el-button link type="warning" :disabled="!firstPhone(row)" @click="addPhoneForUser(row)">拉黑手机号</el-button>
              <el-button link type="danger" :disabled="!firstName(row)" @click="addNameForUser(row)">拉黑姓名</el-button>
            </template>
          </el-table-column>
        </el-table>
        </div>
        <el-pagination
          v-model:current-page="userFilters.page"
          v-model:page-size="userFilters.pageSize"
          class="pager"
          background
          layout="total, prev, pager, next"
          :total="total"
          @current-change="loadUsers"
        />
        </div>
      </el-tab-pane>

      <el-tab-pane label="黑名单" name="blacklist">
        <div class="panel">
        <el-form inline class="filters">
          <el-form-item label="类型">
            <el-select v-model="blacklistFilters.type" clearable placeholder="全部" style="width: 110px">
              <el-option label="手机号" value="phone" />
              <el-option label="姓名" value="name" />
            </el-select>
          </el-form-item>
          <el-form-item label="关键词">
            <el-input v-model="blacklistFilters.keyword" clearable placeholder="手机号/姓名" style="width: 180px" @keyup.enter="searchBlacklist" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="searchBlacklist">查询</el-button>
            <el-button @click="resetBlacklist">重置</el-button>
            <el-button type="danger" @click="openAddDialog('phone')">加入黑名单</el-button>
          </el-form-item>
        </el-form>

        <div class="table-body">
        <el-table v-loading="blacklistLoading" :data="blacklist" stripe height="100%">
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag :type="typeTag(row.type)" size="small">{{ typeText(row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="value" label="值" min-width="160" />
          <el-table-column prop="reason" label="原因" min-width="200" show-overflow-tooltip />
          <el-table-column label="操作人" width="200">
            <template #default="{ row }">{{ row.createdBy?.name || '-' }}</template>
          </el-table-column>
          <el-table-column label="加入时间" min-width="165">
            <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="90">
            <template #default="{ row }">
              <el-button link type="danger" @click="removeEntry(row)">移出</el-button>
            </template>
          </el-table-column>
        </el-table>
        </div>
        <el-pagination
          v-model:current-page="blacklistFilters.page"
          v-model:page-size="blacklistFilters.pageSize"
          class="pager"
          background
          layout="total, prev, pager, next"
          :total="blacklistTotal"
          @current-change="loadBlacklist"
        />
        </div>
      </el-tab-pane>

      <el-tab-pane v-if="isSuperAdmin" label="管理员" name="admins">
        <div class="panel">
        <div class="admin-toolbar">
          <el-button type="primary" @click="openCreateDialog">新建管理员</el-button>
        </div>
        <div class="table-body">
        <el-table v-loading="adminsLoading" :data="admins" stripe height="100%">
          <el-table-column prop="username" label="账号" min-width="140" />
          <el-table-column label="姓名" min-width="200" class-name="nowrap-cell">
            <template #default="{ row }">{{ row.realName || '-' }}</template>
          </el-table-column>
          <el-table-column label="角色" min-width="260">
            <template #default="{ row }">
              <el-tag
                v-for="role in row.roles"
                :key="role.code"
                size="small"
                class="role-tag"
              >
                {{ roleText[role.code] || role.name }}
              </el-tag>
              <span v-if="!row.roles.length">无</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="row.status === 'normal' ? 'success' : 'danger'" size="small">
                {{ row.status === 'normal' ? '正常' : '禁用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="最近登录" min-width="165">
            <template #default="{ row }">{{ formatDateTime(row.lastLoginAt) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="250" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openRoleDialog(row)">设置角色</el-button>
              <el-button
                link
                :type="row.status === 'normal' ? 'warning' : 'success'"
                @click="toggleAdminStatus(row)"
              >
                {{ row.status === 'normal' ? '禁用' : '启用' }}
              </el-button>
              <el-button link type="danger" @click="resetPassword(row)">重置密码</el-button>
            </template>
          </el-table-column>
        </el-table>
        </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-card>
  </div>

  <el-drawer v-model="detailVisible" title="用户详情" size="920px">
    <div v-loading="detailLoading">
      <template v-if="detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="ID">{{ detail.id }}</el-descriptions-item>
          <el-descriptions-item label="用户标识">
            <code class="openid-mask">{{ detail.openidMask || '-' }}</code>
          </el-descriptions-item>
          <el-descriptions-item label="昵称">{{ detail.nickname || '-' }}</el-descriptions-item>
          <el-descriptions-item label="真实姓名">{{ detail.realName || '-' }}</el-descriptions-item>
          <el-descriptions-item label="会员号">{{ detail.memberNo || '-' }}</el-descriptions-item>
          <el-descriptions-item label="手机号" :span="2">{{ detail.phones.join(' / ') || '-' }}</el-descriptions-item>
          <el-descriptions-item label="姓名记录" :span="2">{{ detail.names.join(' / ') || '-' }}</el-descriptions-item>
          <el-descriptions-item label="报名次数">{{ detail.registrationCount }}</el-descriptions-item>
          <el-descriptions-item label="黑名单">
            <el-tag :type="detail.blacklisted ? 'danger' : 'success'" size="small">
              {{ detail.blacklisted ? '已拉黑' : '正常' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>
        <div class="detail-actions">
          <el-button type="warning" plain @click="addPhoneForUser(detail)">拉黑手机号</el-button>
          <el-button type="danger" plain @click="addNameForUser(detail)">拉黑姓名</el-button>
        </div>
        <div class="detail-section-head">
          <h4>报名记录（{{ detail.registrations.length }}）</h4>
          <el-button link type="primary" @click="goUserRegistrations">查看全部报名</el-button>
        </div>
        <el-input
          v-model="registrationKeyword"
          clearable
          placeholder="搜索报名编号/姓名/手机号/活动/场次"
          class="registration-search"
        />
        <el-table :data="filteredRegistrations" size="small" empty-text="没有匹配的报名记录">
          <el-table-column
            prop="registrationNo"
            label="报名编号"
            width="220"
            class-name="nowrap-cell"
          />
          <el-table-column label="报名人" width="200" class-name="nowrap-cell">
            <template #default="{ row }">{{ row.displayName || '-' }}</template>
          </el-table-column>
          <el-table-column label="手机号" width="120">
            <template #default="{ row }">{{ row.displayPhone || '-' }}</template>
          </el-table-column>
          <el-table-column prop="activityTitle" label="活动" min-width="140" show-overflow-tooltip />
          <el-table-column label="场次" width="90">
            <template #default="{ row }">{{ row.sessionName || '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="95">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" size="small">
                {{ row.statusText || row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="提交时间" width="150">
            <template #default="{ row }">{{ formatDateTime(row.submittedAt) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="70" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="goRegistration(row)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </div>
  </el-drawer>

  <el-dialog v-model="dialogVisible" :title="dialogTitle" width="480px">
    <el-form label-width="70px">
      <el-form-item label="类型">
        <el-radio-group v-model="blacklistForm.type">
          <el-radio value="phone">手机号</el-radio>
          <el-radio value="name">姓名</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item :label="blacklistForm.type === 'phone' ? '手机号' : '姓名'">
        <el-input v-model="blacklistForm.value" :placeholder="blacklistForm.type === 'phone' ? '请输入手机号' : '请输入姓名'" />
      </el-form-item>
      <el-form-item label="原因">
        <el-input v-model="blacklistForm.reason" type="textarea" :rows="3" maxlength="500" show-word-limit placeholder="选填" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="danger" :loading="dialogSaving" @click="saveBlacklist">确认加入</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="roleDialogVisible" title="设置管理员角色" width="420px">
    <div v-if="editingAdmin" class="role-target">账号：{{ editingAdmin.username }}</div>
    <el-checkbox-group v-model="selectedRoleCodes">
      <el-checkbox value="activity_admin">活动管理员</el-checkbox>
      <el-checkbox value="project_admin">项目管理员</el-checkbox>
    </el-checkbox-group>
    <div class="role-tip">活动管理员只看到非冻结活动；项目管理员可看到全部活动。</div>
    <template #footer>
      <el-button @click="roleDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="roleSaving" @click="saveRoles">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="createDialogVisible" title="新建管理员" width="480px">
    <el-form label-width="90px">
      <el-form-item label="登录账号" required>
        <el-input v-model="createForm.username" maxlength="50" placeholder="3-50 位字母、数字、下划线" />
      </el-form-item>
      <el-form-item label="真实姓名">
        <el-input v-model="createForm.realName" maxlength="50" />
      </el-form-item>
      <el-form-item label="手机号">
        <el-input v-model="createForm.phone" maxlength="20" />
      </el-form-item>
      <el-form-item label="初始密码" required>
        <el-input v-model="createForm.password" type="password" show-password placeholder="至少 8 位" />
      </el-form-item>
      <el-form-item label="确认密码" required>
        <el-input v-model="createForm.confirmPassword" type="password" show-password />
      </el-form-item>
      <el-form-item label="管理员角色" required>
        <el-checkbox-group v-model="createForm.roleCodes">
          <el-checkbox value="activity_admin">活动管理员</el-checkbox>
          <el-checkbox value="project_admin">项目管理员</el-checkbox>
        </el-checkbox-group>
      </el-form-item>
      <el-form-item>
        <span class="role-tip">新账号首次登录必须修改初始密码。</span>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="createDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="createSaving" @click="saveNewAdmin">创建</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.openid-mask {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  color: #606266;
  white-space: nowrap;
}
.users-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.users-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.users-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.users-card :deep(.el-tabs) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.users-card :deep(.el-tabs__header) {
  flex: 0 0 auto;
}
.users-card :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
}
.users-card :deep(.el-tab-pane) {
  height: 100%;
}
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.table-body {
  flex: 1;
  min-height: 0;
}
.table-body :deep(.el-table) {
  height: 100%;
}
.filters {
  flex: 0 0 auto;
  margin-bottom: 8px;
}
.pager {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
.detail-actions {
  margin: 16px 0;
}
.detail-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.registration-search {
  margin-bottom: 10px;
}
.role-tag {
  margin-right: 6px;
}
.admin-toolbar {
  flex: 0 0 auto;
  margin-bottom: 12px;
}
.role-target {
  margin-bottom: 12px;
  color: #606266;
}
.role-tip {
  margin-top: 12px;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}
h4 {
  margin: 18px 0 10px;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
</style>
