<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  closeSurvey,
  createSurvey,
  deleteSurvey,
  duplicateSurvey,
  getSurveys,
  publishSurvey,
} from '@/api/admin'
import type { SurveyListItem } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const router = useRouter()
const authStore = useAuthStore()
const canManage = computed(() => {
  const permissions = authStore.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('survey:manage')
})

const loading = ref(false)
const rows = ref<SurveyListItem[]>([])
const total = ref(0)
const filters = reactive({
  keyword: '',
  status: '',
  page: 1,
  pageSize: 20,
})

const createDialog = ref(false)
const creating = ref(false)
const createTitle = ref('')

async function load() {
  loading.value = true
  try {
    const data = await getSurveys({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      status: filters.status || undefined,
    })
    rows.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function search() {
  filters.page = 1
  load()
}

function reset() {
  filters.keyword = ''
  filters.status = ''
  filters.page = 1
  load()
}

function openCreate() {
  createTitle.value = ''
  createDialog.value = true
}

async function submitCreate() {
  const title = createTitle.value.trim()
  if (!title) {
    ElMessage.warning('请输入问卷标题')
    return
  }
  creating.value = true
  try {
    const created = await createSurvey({ title })
    ElMessage.success('问卷草稿已创建')
    createDialog.value = false
    router.push(`/surveys/${created.id}/edit`)
  } finally {
    creating.value = false
  }
}

function openSurvey(row: SurveyListItem) {
  if (canManage.value) {
    router.push(`/surveys/${row.id}/edit`)
  } else {
    router.push(`/surveys/${row.id}/stats`)
  }
}

function surveyState(row: SurveyListItem): { text: string; type: 'info' | 'success' | 'warning' | 'danger' } {
  const map: Record<string, { text: string; type: 'info' | 'success' | 'warning' | 'danger' }> = {
    draft: { text: '草稿', type: 'info' },
    not_started: { text: '未开始', type: 'warning' },
    open: { text: '进行中', type: 'success' },
    ended: { text: '已结束', type: 'info' },
    closed: { text: '已停止', type: 'danger' },
  }
  return map[row.fillState] || { text: row.status, type: 'info' }
}

function ruleText(row: SurveyListItem) {
  const parts = [row.requireLogin ? '需登录' : '匿名可填']
  if (row.limitOnePerUser) parts.push('限填 1 次')
  return parts.join(' · ')
}

async function handlePublish(row: SurveyListItem) {
  if (row.questionCount === 0) {
    ElMessage.warning('请先进入编辑页添加题目后再发布')
    router.push(`/surveys/${row.id}/edit`)
    return
  }
  if (row.endAt && new Date(row.endAt.replace(' ', 'T')).getTime() <= Date.now()) {
    ElMessage.warning('问卷结束时间已过，请先修改结束时间后再发布')
    router.push(`/surveys/${row.id}/edit`)
    return
  }
  const republish = row.status === 'closed'
  try {
    await ElMessageBox.confirm(
      republish
        ? `确认重新发布问卷「${row.title}」？将按当前起止时间恢复收集。`
        : `确认发布问卷「${row.title}」？将按当前起止时间开放填写。`,
      republish ? '重新发布问卷' : '发布问卷',
      {
        type: 'info',
        confirmButtonText: republish ? '重新发布' : '发布',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  const updated = await publishSurvey(row.id)
  const prefix = republish ? '问卷已重新发布' : '问卷已发布'
  if (updated.fillState === 'not_started') {
    ElMessage.success(`${prefix}，将于 ${formatDateTime(updated.startAt)} 开始`)
  } else {
    ElMessage.success(prefix)
  }
  await load()
}

async function handleClose(row: SurveyListItem) {
  try {
    await ElMessageBox.confirm(`确认停止收集「${row.title}」？停止后用户将不能继续提交。`, '停止问卷', {
      type: 'warning',
      confirmButtonText: '停止',
    })
  } catch {
    return
  }
  await closeSurvey(row.id)
  ElMessage.success('问卷已停止收集')
  await load()
}

async function handleDuplicate(row: SurveyListItem) {
  try {
    await ElMessageBox.confirm(`确认复制问卷「${row.title}」？将生成一份新的草稿问卷。`, '复制问卷')
  } catch {
    return
  }
  const created = await duplicateSurvey(row.id)
  ElMessage.success('问卷已复制为草稿')
  await load()
  router.push(`/surveys/${created.id}/edit`)
}

async function handleDelete(row: SurveyListItem) {
  try {
    await ElMessageBox.confirm(`确认删除问卷「${row.title}」？删除后不可恢复。`, '删除问卷', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  await deleteSurvey(row.id)
  ElMessage.success('问卷已删除')
  await load()
}

function handleMore(command: string, row: SurveyListItem) {
  if (command === 'duplicate') handleDuplicate(row)
  if (command === 'delete') handleDelete(row)
}

onMounted(load)
</script>

<template>
  <div class="surveys-page">
    <el-card shadow="never" class="top-card">
      <el-form :inline="true" class="filter">
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="问卷标题/说明"
            clearable
            style="width: 200px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 130px">
            <el-option label="草稿" value="draft" />
            <el-option label="未开始" value="not_started" />
            <el-option label="进行中" value="open" />
            <el-option label="已结束" value="ended" />
            <el-option label="已停止" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button v-if="canManage" type="success" @click="openCreate">新建问卷</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card" shadow="never">
      <div class="table-body">
        <el-table v-loading="loading" :data="rows" border height="100%">
          <el-table-column label="问卷" min-width="150">
            <template #default="{ row }">
              <el-link type="primary" :underline="false" @click="openSurvey(row)">
                {{ row.title }}
              </el-link>
              <div v-if="row.description" class="subtitle ellipsis">{{ row.description }}</div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="88">
            <template #default="{ row }">
              <el-tag :type="surveyState(row).type">{{ surveyState(row).text }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="题目数" width="76" align="center">
            <template #default="{ row }">{{ row.questionCount }} 题</template>
          </el-table-column>
          <el-table-column label="回收数" width="80" align="center">
            <template #default="{ row }">{{ row.responseCount }}</template>
          </el-table-column>
          <el-table-column label="填写规则" width="140">
            <template #default="{ row }">{{ ruleText(row) }}</template>
          </el-table-column>
          <el-table-column label="有效期" width="190">
            <template #default="{ row }">
              <div class="period-cell">
                <div>开始：{{ row.startAt ? formatDateTime(row.startAt) : '不限' }}</div>
                <div>结束：{{ row.endAt ? formatDateTime(row.endAt) : '不限' }}</div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="190" class-name="nowrap-cell">
            <template #default="{ row }">
              <div class="action-group">
                <el-button v-if="canManage" link type="primary" @click="router.push(`/surveys/${row.id}/edit`)">
                  编辑
                </el-button>
                <el-button link type="info" @click="router.push(`/surveys/${row.id}/stats`)">结果</el-button>
                <template v-if="canManage">
                  <el-button
                    v-if="row.status === 'published' && (row.fillState === 'not_started' || row.fillState === 'open')"
                    link
                    type="warning"
                    @click="handleClose(row)"
                  >
                    停止
                  </el-button>
                  <el-button
                    v-else-if="row.status === 'draft' || row.status === 'closed'"
                    link
                    type="success"
                    @click="handlePublish(row)"
                  >
                    {{ row.status === 'closed' ? '重发' : '发布' }}
                  </el-button>
                  <el-dropdown trigger="click" @command="(cmd: string) => handleMore(cmd, row)">
                    <el-button link type="primary" class="more-button">更多</el-button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="duplicate">复制问卷</el-dropdown-item>
                        <el-dropdown-item
                          v-if="row.responseCount === 0"
                          command="delete"
                          divided
                        >
                          <span class="danger-text">删除问卷</span>
                        </el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </template>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-pagination
        v-model:current-page="filters.page"
        v-model:page-size="filters.pageSize"
        class="pagination"
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :page-sizes="[10, 20, 50]"
        @current-change="load"
        @size-change="search"
      />
    </el-card>

    <el-dialog v-model="createDialog" title="新建问卷" width="460px">
      <el-form label-width="88px">
        <el-form-item label="问卷标题" required>
          <el-input
            v-model="createTitle"
            maxlength="100"
            show-word-limit
            placeholder="请输入问卷标题"
            @keyup.enter="submitCreate"
          />
        </el-form-item>
        <el-form-item>
          <div class="dialog-tip">创建后进入问卷编辑页，配置题目、填写规则和起止时间。</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">创建并编辑</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.surveys-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.top-card {
  flex: 0 0 auto;
}
.filter {
  margin-bottom: -18px;
}
.table-card {
  flex: 1;
  min-height: 0;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
}
.table-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.table-body {
  flex: 1;
  min-height: 0;
}
.table-body :deep(.el-table) {
  height: 100%;
}
:deep(.el-table .cell) {
  padding-left: 8px;
  padding-right: 8px;
}
.pagination {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
.period-cell {
  font-size: 13px;
  line-height: 1.55;
  color: #606266;
  white-space: nowrap;
}
.subtitle {
  margin-top: 4px;
  color: #909399;
  font-size: 12px;
  max-width: 280px;
}
.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
.action-group {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
  line-height: 1;
  vertical-align: middle;
}
.action-group :deep(.el-button) {
  margin-left: 0;
  padding-top: 0;
  padding-bottom: 0;
  height: 22px;
  line-height: 22px;
}
.action-group :deep(.el-button + .el-button) {
  margin-left: 0;
}
.action-group :deep(.el-dropdown) {
  display: inline-flex;
  align-items: center;
  height: 22px;
  line-height: 22px;
  vertical-align: middle;
}
.action-group :deep(.el-dropdown .el-button) {
  margin-left: 0;
}
.danger-text {
  color: #f56c6c;
}
.dialog-tip {
  color: #909399;
  font-size: 12px;
  line-height: 1.7;
}
</style>
