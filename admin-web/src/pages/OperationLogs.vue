<script setup lang="ts">
import { nextTick, onMounted, reactive, ref } from 'vue'

import { getOperationLogs } from '@/api/admin'
import type { OperationLogItem } from '@/api/types'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const rows = ref<OperationLogItem[]>([])
const total = ref(0)
const filters = reactive({
  keyword: '',
  action: '',
  page: 1,
  pageSize: 20,
})

async function load() {
  loading.value = true
  try {
    const data = await getOperationLogs({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      action: filters.action || undefined,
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
  filters.action = ''
  filters.page = 1
  load()
}

function detailText(detail?: Record<string, unknown> | null) {
  if (!detail) return '-'
  return JSON.stringify(detail)
}

function targetText(row: OperationLogItem) {
  return `${row.targetType || '-'}${row.targetId ? ` #${row.targetId}` : ''}`
}

const tooltip = reactive({
  visible: false,
  text: '',
  x: 0,
  y: 0,
})
const tooltipRef = ref<HTMLElement | null>(null)

function positionTooltip(event: MouseEvent) {
  const element = tooltipRef.value
  const width = element?.offsetWidth || 0
  const height = element?.offsetHeight || 0
  const edge = 12
  let x = event.clientX + 14
  let y = event.clientY + 18
  if (x + width > window.innerWidth - edge) {
    x = Math.max(edge, window.innerWidth - width - edge)
  }
  if (y + height > window.innerHeight - edge) {
    y = Math.max(edge, event.clientY - height - 18)
  }
  tooltip.x = x
  tooltip.y = y
}

function showTooltip(event: MouseEvent, text: string) {
  tooltip.text = text || '-'
  tooltip.x = event.clientX + 14
  tooltip.y = event.clientY + 18
  tooltip.visible = true
  nextTick(() => positionTooltip(event))
}

function moveTooltip(event: MouseEvent) {
  if (tooltip.visible) positionTooltip(event)
}

function hideTooltip() {
  tooltip.visible = false
}

onMounted(load)
</script>

<template>
  <div class="logs-page">
    <el-card shadow="never" class="log-card">
      <el-form inline class="filters">
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            clearable
            placeholder="动作/目标/IP"
            style="width: 200px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="动作">
          <el-input
            v-model="filters.action"
            clearable
            placeholder="如 POST /admin/v1/activities"
            style="width: 280px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
      </el-form>

      <div class="table-body">
        <el-table v-loading="loading" :data="rows" border height="100%">
        <el-table-column label="时间" width="170">
          <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column label="操作人" width="200">
          <template #default="{ row }">
            {{ row.operator?.name || row.operator?.username || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="动作" min-width="280">
          <template #default="{ row }">
            <div
              class="ellipsis-text"
              @mouseenter="showTooltip($event, row.action)"
              @mousemove="moveTooltip"
              @mouseleave="hideTooltip"
            >
              {{ row.action }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="目标" width="200" class-name="nowrap-cell">
          <template #default="{ row }">
            <div
              class="ellipsis-text"
              @mouseenter="showTooltip($event, targetText(row))"
              @mousemove="moveTooltip"
              @mouseleave="hideTooltip"
            >
              {{ targetText(row) }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="ip" label="IP" width="140" />
        <el-table-column label="详情" min-width="320">
          <template #default="{ row }">
            <div
              class="ellipsis-text"
              @mouseenter="showTooltip($event, detailText(row.detail))"
              @mousemove="moveTooltip"
              @mouseleave="hideTooltip"
            >
              {{ detailText(row.detail) }}
            </div>
          </template>
        </el-table-column>
        </el-table>
      </div>

      <el-pagination
        v-model:current-page="filters.page"
        v-model:page-size="filters.pageSize"
        class="pager"
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :page-sizes="[10, 20, 50]"
        @current-change="load"
        @size-change="search"
      />
    </el-card>
    <div
      v-if="tooltip.visible"
      ref="tooltipRef"
      class="log-tooltip"
      :style="{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }"
    >
      {{ tooltip.text }}
    </div>
  </div>
</template>

<style scoped>
.logs-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.log-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.log-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.filters {
  flex: 0 0 auto;
  margin-bottom: 8px;
}
.table-body {
  flex: 1;
  min-height: 0;
}
.table-body :deep(.el-table) {
  height: 100%;
}
.pager {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
:deep(.el-table .cell) {
  white-space: nowrap;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
.ellipsis-text {
  display: block;
  width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: default;
}
.log-tooltip {
  position: fixed;
  z-index: 9999;
  max-width: min(720px, calc(100vw - 24px));
  max-height: calc(100vh - 24px);
  overflow-y: auto;
  padding: 10px 12px;
  border-radius: 6px;
  background: #303133;
  color: #ffffff;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
  pointer-events: none;
}
</style>
