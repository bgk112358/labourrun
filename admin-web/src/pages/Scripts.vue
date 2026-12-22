<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  createScript,
  deleteScript,
  getScriptPublicRoomSetting,
  getScripts,
  offlineScript,
  publishScript,
  updateScriptPublicRoomSetting,
} from '@/api/admin'
import type { ScriptListItem } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'
import {
  scriptDifficultyText,
  scriptGameModeText,
  scriptStatusTagType,
  scriptStatusText,
  scriptTypeLabel,
  showPublishError,
} from '@/utils/script'

const router = useRouter()
const authStore = useAuthStore()
const canManageScripts = computed(() => {
  const permissions = authStore.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('script:manage')
})
const loading = ref(false)
const publicRoomEnabled = ref(true)
const publicRoomLoaded = ref(false)
const publicRoomSaving = ref(false)
const rows = ref<ScriptListItem[]>([])
const total = ref(0)
const filters = reactive({
  gameMode: '',
  keyword: '',
  status: '',
  difficulty: '',
  page: 1,
  pageSize: 20,
})

const createDialog = ref(false)
const creating = ref(false)
const createForm = reactive({
  gameMode: 'multi',
  title: '',
})

async function load() {
  loading.value = true
  try {
    const data = await getScripts({
      page: filters.page,
      pageSize: filters.pageSize,
      gameMode: filters.gameMode || undefined,
      keyword: filters.keyword || undefined,
      status: filters.status || undefined,
      difficulty: filters.difficulty || undefined,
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
  filters.gameMode = ''
  filters.keyword = ''
  filters.status = ''
  filters.difficulty = ''
  filters.page = 1
  load()
}

function openCreate() {
  createForm.gameMode = 'multi'
  createForm.title = ''
  createDialog.value = true
}

async function submitCreate() {
  const title = createForm.title.trim()
  if (!title) {
    ElMessage.warning('请输入剧本名称')
    return
  }
  creating.value = true
  try {
    const isMulti = createForm.gameMode === 'multi'
    const created = await createScript({
      gameMode: createForm.gameMode,
      title,
      summary: '',
      minPlayers: isMulti ? 4 : 1,
      maxPlayers: isMulti ? 4 : 1,
      durationMinutes: isMulti ? 90 : 15,
    })
    ElMessage.success('草稿已创建')
    createDialog.value = false
    router.push(`/scripts/${created.id}/edit`)
  } finally {
    creating.value = false
  }
}

async function handlePublish(row: ScriptListItem) {
  try {
    await ElMessageBox.confirm(`确认发布「${row.title}」？发布会校验全部内容。`, '发布剧本')
  } catch {
    return
  }
  try {
    await publishScript(row.id)
    ElMessage.success('剧本已发布')
    await load()
  } catch (error) {
    showPublishError(error)
  }
}

async function handleOffline(row: ScriptListItem) {
  try {
    await ElMessageBox.confirm(`确认下架「${row.title}」？已开始的房间不受影响。`, '下架剧本')
  } catch {
    return
  }
  await offlineScript(row.id)
  ElMessage.success('已下架')
  await load()
}

async function handleDelete(row: ScriptListItem) {
  try {
    await ElMessageBox.confirm(`确认删除草稿「${row.title}」？删除后不可恢复。`, '删除剧本', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteScript(row.id)
  ElMessage.success('已删除')
  await load()
}

function gameModeLabel(mode: string) {
  return scriptGameModeText[mode] || mode
}

async function loadPublicRoomSetting() {
  try {
    const data = await getScriptPublicRoomSetting()
    publicRoomEnabled.value = Boolean(data.publicRoomEnabled)
    publicRoomLoaded.value = true
  } catch {
    publicRoomLoaded.value = false
  }
}

async function handlePublicRoomToggle(value: string | number | boolean) {
  const enabled = Boolean(value)
  if (!canManageScripts.value) {
    publicRoomEnabled.value = !enabled
    ElMessage.warning('无权限修改公开房间功能')
    return
  }
  publicRoomSaving.value = true
  try {
    const data = await updateScriptPublicRoomSetting(enabled)
    publicRoomEnabled.value = Boolean(data.publicRoomEnabled)
    ElMessage.success(data.publicRoomEnabled ? '公开房间功能已开启' : '公开房间功能已关闭')
  } catch {
    publicRoomEnabled.value = !enabled
  } finally {
    publicRoomSaving.value = false
  }
}

onMounted(() => {
  load()
  loadPublicRoomSetting()
})
</script>

<template>
  <div class="scripts-page">
    <el-card shadow="never" class="top-card">
      <div class="public-setting-bar">
        <div class="public-setting-main">
          <span class="public-setting-label">公开房间功能</span>
          <el-switch
            v-model="publicRoomEnabled"
            :disabled="!canManageScripts || publicRoomSaving || !publicRoomLoaded"
            :loading="publicRoomSaving"
            active-text="开启"
            inactive-text="关闭"
            @change="handlePublicRoomToggle"
          />
        </div>
        <div class="public-setting-desc">
          {{
            publicRoomEnabled
              ? '已开启：房主可将等待中的房间公开到小程序“公开房间”列表。'
              : '已关闭：小程序不展示公开房间列表，房主不能将房间设为公开。'
          }}
        </div>
      </div>
      <el-form :inline="true" class="filter">
        <el-form-item label="类型">
          <el-select v-model="filters.gameMode" placeholder="全部" clearable style="width: 130px">
            <el-option label="多人剧本" value="multi" />
            <el-option label="单人推理" value="solo" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="剧本名称/作者"
            clearable
            style="width: 190px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="草稿" value="draft" />
            <el-option label="已发布" value="published" />
            <el-option label="已下架" value="offline" />
          </el-select>
        </el-form-item>
        <el-form-item label="难度">
          <el-select v-model="filters.difficulty" placeholder="全部" clearable style="width: 110px">
            <el-option label="简单" value="easy" />
            <el-option label="中等" value="medium" />
            <el-option label="困难" value="hard" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button type="success" @click="openCreate">新建剧本</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card" shadow="never">
      <div class="table-body">
      <el-table v-loading="loading" :data="rows" border height="100%">
        <el-table-column label="封面" width="126">
          <template #default="{ row }">
            <el-image
              v-if="row.coverUrl"
              :src="row.coverUrl"
              :preview-src-list="[row.coverUrl]"
              preview-teleported
              fit="cover"
              class="cover-thumb"
            />
            <div v-else class="cover-empty">暂无封面</div>
          </template>
        </el-table-column>
        <el-table-column label="剧本" min-width="220">
          <template #default="{ row }">
            <el-link type="primary" :underline="false" @click="router.push(`/scripts/${row.id}`)">
              {{ row.title }}
            </el-link>
            <div v-if="row.subtitle" class="subtitle ellipsis">{{ row.subtitle }}</div>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="150">
          <template #default="{ row }">
            <el-tag :type="row.gameMode === 'solo' ? 'warning' : 'primary'">
              {{ scriptTypeLabel(row) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="难度" width="80">
          <template #default="{ row }">{{ scriptDifficultyText[row.difficulty] || row.difficulty }}</template>
        </el-table-column>
        <el-table-column label="时长" width="95">
          <template #default="{ row }">{{ row.durationMinutes }} 分钟</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="scriptStatusTagType(row.status)">
              {{ scriptStatusText[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="更新时间" width="150">
          <template #default="{ row }">{{ formatDateTime(row.updatedAt) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="router.push(`/scripts/${row.id}/edit`)">编辑</el-button>
            <el-button
              v-if="['draft', 'offline'].includes(row.status)"
              link
              type="success"
              @click="handlePublish(row)"
            >
              发布
            </el-button>
            <el-button
              v-if="row.status === 'published'"
              link
              type="warning"
              @click="handleOffline(row)"
            >
              下架
            </el-button>
            <el-button
              v-if="row.status === 'draft'"
              link
              type="danger"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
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

    <el-dialog v-model="createDialog" title="新建剧本" width="460px">
      <el-form label-width="88px">
        <el-form-item label="剧本类型">
          <el-radio-group v-model="createForm.gameMode">
            <el-radio value="multi">{{ gameModeLabel('multi') }}</el-radio>
            <el-radio value="solo">{{ gameModeLabel('solo') }}</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="剧本名称">
          <el-input
            v-model="createForm.title"
            maxlength="100"
            show-word-limit
            placeholder="请输入剧本名称"
            @keyup.enter="submitCreate"
          />
        </el-form-item>
        <el-form-item>
          <div class="dialog-tip">
            {{
              createForm.gameMode === 'multi'
                ? '创建后进入多人剧本编辑页，配置角色、分幕剧情、线索、任务、投票和结局复盘。'
                : '创建后进入单人推理编辑页，配置案情背景、线索、题目、解析和完整真相。'
            }}
          </div>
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
.scripts-page {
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
.public-setting-bar {
  margin-bottom: 14px;
  padding: 12px 14px;
  border-radius: 6px;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
}
.public-setting-main {
  display: flex;
  align-items: center;
  gap: 12px;
}
.public-setting-label {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.public-setting-desc {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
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
.cover-thumb {
  width: 100px;
  height: 56px;
  border-radius: 4px;
  display: block;
}
.cover-empty {
  width: 100px;
  height: 56px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #a8abb2;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.subtitle {
  margin-top: 4px;
  color: #909399;
  font-size: 12px;
  max-width: 240px;
}
.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pagination {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
.dialog-tip {
  color: #909399;
  font-size: 12px;
  line-height: 1.7;
}
</style>
