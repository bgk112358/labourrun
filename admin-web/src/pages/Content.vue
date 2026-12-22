<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createBanner,
  createNotice,
  deleteBanner,
  deleteNotice,
  getBanners,
  getNotices,
  updateBanner,
  updateNotice,
  uploadBannerImage,
} from '@/api/admin'
import type { ContentBanner, ContentNotice } from '@/api/types'
import { formatDateTime } from '@/utils/format'

const activeTab = ref('banners')
const loading = ref(false)
const banners = ref<ContentBanner[]>([])
const notices = ref<ContentNotice[]>([])

const bannerDialog = ref(false)
const bannerSaving = ref(false)
const bannerUploading = ref(false)
const bannerForm = reactive({
  id: '',
  imageUrl: '',
  linkType: 'none',
  linkValue: '',
  sort: 0,
  status: 1,
  startAt: '',
  endAt: '',
})

const noticeDialog = ref(false)
const noticeSaving = ref(false)
const noticeForm = reactive({
  id: '',
  title: '',
  content: '',
  type: 'scroll',
  sort: 0,
  status: 1,
  publishedAt: '',
})

async function load() {
  loading.value = true
  try {
    const [bannerList, noticeList] = await Promise.all([getBanners(), getNotices()])
    banners.value = bannerList
    notices.value = noticeList
  } finally {
    loading.value = false
  }
}

function openBanner(item?: ContentBanner) {
  Object.assign(bannerForm, {
    id: item?.id || '',
    imageUrl: item?.imageUrl || '',
    linkType: item?.linkType || 'none',
    linkValue: item?.linkValue || '',
    sort: item?.sort ?? 0,
    status: item?.status ?? 1,
    startAt: item?.startAt || '',
    endAt: item?.endAt || '',
  })
  bannerDialog.value = true
}

async function handleBannerUpload(options: any) {
  bannerUploading.value = true
  try {
    const result = await uploadBannerImage(options.file as File)
    bannerForm.imageUrl = result.url
    options.onSuccess?.(result)
    ElMessage.success('Banner 图片已上传')
  } catch (err) {
    options.onError?.(err)
  } finally {
    bannerUploading.value = false
  }
}

async function saveBanner() {
  if (!bannerForm.imageUrl) {
    ElMessage.warning('请上传 Banner 图片')
    return
  }
  if (bannerForm.linkType !== 'none' && !bannerForm.linkValue.trim()) {
    ElMessage.warning('请填写跳转目标')
    return
  }
  bannerSaving.value = true
  try {
    const payload = {
      imageUrl: bannerForm.imageUrl,
      linkType: bannerForm.linkType,
      linkValue: bannerForm.linkType === 'none' ? null : bannerForm.linkValue.trim(),
      sort: bannerForm.sort,
      status: bannerForm.status,
      startAt: bannerForm.startAt || null,
      endAt: bannerForm.endAt || null,
    }
    if (bannerForm.id) await updateBanner(bannerForm.id, payload)
    else await createBanner(payload)
    ElMessage.success('Banner 已保存')
    bannerDialog.value = false
    await load()
  } finally {
    bannerSaving.value = false
  }
}

async function removeBanner(item: ContentBanner) {
  try {
    await ElMessageBox.confirm('确认删除该 Banner？', '删除 Banner', { type: 'warning' })
  } catch {
    return
  }
  await deleteBanner(item.id)
  ElMessage.success('已删除')
  await load()
}

function openNotice(item?: ContentNotice) {
  Object.assign(noticeForm, {
    id: item?.id || '',
    title: item?.title || '',
    content: item?.content || '',
    type: item?.type || 'scroll',
    sort: item?.sort ?? 0,
    status: item?.status ?? 1,
    publishedAt: item?.publishedAt || '',
  })
  noticeDialog.value = true
}

async function saveNotice() {
  if (!noticeForm.title.trim() || !noticeForm.content.trim()) {
    ElMessage.warning('请填写公告标题和内容')
    return
  }
  noticeSaving.value = true
  try {
    const payload = {
      title: noticeForm.title.trim(),
      content: noticeForm.content.trim(),
      type: noticeForm.type,
      sort: noticeForm.sort,
      status: noticeForm.status,
      publishedAt: noticeForm.publishedAt || null,
    }
    if (noticeForm.id) await updateNotice(noticeForm.id, payload)
    else await createNotice(payload)
    ElMessage.success('公告已保存')
    noticeDialog.value = false
    await load()
  } finally {
    noticeSaving.value = false
  }
}

async function removeNotice(item: ContentNotice) {
  try {
    await ElMessageBox.confirm('确认删除该公告？', '删除公告', { type: 'warning' })
  } catch {
    return
  }
  await deleteNotice(item.id)
  ElMessage.success('已删除')
  await load()
}

function linkTypeText(type: string) {
  if (type === 'activity') return '活动'
  if (type === 'url') return '链接'
  return '无跳转'
}

onMounted(load)
</script>

<template>
  <div v-loading="loading">
    <div class="content-shell">
    <el-card shadow="never" class="content-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="Banner 管理" name="banners">
          <div class="panel">
          <div class="toolbar">
            <el-button type="primary" @click="openBanner()">新增 Banner</el-button>
          </div>
          <div class="table-body">
          <el-table :data="banners" border height="100%">
            <el-table-column label="图片" width="150">
              <template #default="{ row }">
                <el-image
                  :src="row.imageUrl"
                  fit="cover"
                  class="banner-thumb"
                  :preview-src-list="[row.imageUrl]"
                />
              </template>
            </el-table-column>
            <el-table-column label="跳转" min-width="180">
              <template #default="{ row }">
                {{ linkTypeText(row.linkType) }}<span v-if="row.linkValue">：{{ row.linkValue }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="sort" label="排序" width="80" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
                  {{ row.status === 1 ? '启用' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="有效期" min-width="220">
              <template #default="{ row }">
                {{ formatDateTime(row.startAt) }} ~ {{ formatDateTime(row.endAt) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openBanner(row)">编辑</el-button>
                <el-button link type="danger" @click="removeBanner(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="公告管理" name="notices">
          <div class="panel">
          <div class="toolbar">
            <el-button type="primary" @click="openNotice()">新增公告</el-button>
          </div>
          <div class="table-body">
          <el-table :data="notices" border height="100%">
            <el-table-column prop="title" label="标题" min-width="180" />
            <el-table-column label="类型" width="100">
              <template #default="{ row }">
                {{ row.type === 'popup' ? '弹窗' : '滚动条' }}
              </template>
            </el-table-column>
            <el-table-column prop="content" label="内容" min-width="260" show-overflow-tooltip />
            <el-table-column prop="sort" label="排序" width="80" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
                  {{ row.status === 1 ? '启用' : '停用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="发布时间" min-width="160">
              <template #default="{ row }">{{ formatDateTime(row.publishedAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openNotice(row)">编辑</el-button>
                <el-button link type="danger" @click="removeNotice(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
    </div>

    <el-dialog v-model="bannerDialog" :title="bannerForm.id ? '编辑 Banner' : '新增 Banner'" width="560px">
      <el-form label-width="90px">
        <el-form-item label="Banner 图" required>
          <div class="banner-upload">
            <el-image v-if="bannerForm.imageUrl" :src="bannerForm.imageUrl" fit="cover" class="banner-preview" />
            <el-upload
              :show-file-list="false"
              accept="image/jpeg,image/png,image/webp"
              :http-request="handleBannerUpload"
            >
              <el-button :loading="bannerUploading">上传图片</el-button>
            </el-upload>
            <span class="tip">建议 2:1，服务端裁剪为 1200×600，≤5MB</span>
          </div>
        </el-form-item>
        <el-form-item label="跳转类型">
          <el-select v-model="bannerForm.linkType" style="width: 100%">
            <el-option label="无跳转" value="none" />
            <el-option label="活动详情" value="activity" />
            <el-option label="外部链接" value="url" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="bannerForm.linkType !== 'none'" label="跳转目标">
          <el-input
            v-model="bannerForm.linkValue"
            :placeholder="bannerForm.linkType === 'activity' ? '活动 ID' : 'https://...'"
          />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="bannerForm.sort" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="bannerForm.status" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="生效开始">
          <el-date-picker
            v-model="bannerForm.startAt"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="生效结束">
          <el-date-picker
            v-model="bannerForm.endAt"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="bannerDialog = false">取消</el-button>
        <el-button type="primary" :loading="bannerSaving" @click="saveBanner">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="noticeDialog" :title="noticeForm.id ? '编辑公告' : '新增公告'" width="560px">
      <el-form label-width="90px">
        <el-form-item label="标题" required>
          <el-input v-model="noticeForm.title" maxlength="100" />
        </el-form-item>
        <el-form-item label="内容" required>
          <el-input v-model="noticeForm.content" type="textarea" :rows="5" maxlength="5000" />
        </el-form-item>
        <el-form-item label="展示方式">
          <el-radio-group v-model="noticeForm.type">
            <el-radio value="scroll">首页滚动条</el-radio>
            <el-radio value="popup">进入弹窗</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="noticeForm.sort" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="noticeForm.status" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="发布时间">
          <el-date-picker
            v-model="noticeForm.publishedAt"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="noticeDialog = false">取消</el-button>
        <el-button type="primary" :loading="noticeSaving" @click="saveNotice">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.content-shell {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.content-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.content-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.content-card :deep(.el-tabs) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.content-card :deep(.el-tabs__header) {
  flex: 0 0 auto;
}
.content-card :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
}
.content-card :deep(.el-tab-pane) {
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
.toolbar {
  flex: 0 0 auto;
  margin-bottom: 12px;
}
.banner-thumb {
  width: 120px;
  height: 60px;
  border-radius: 6px;
}
.banner-upload {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.banner-preview {
  width: 240px;
  height: 120px;
  border-radius: 6px;
}
.tip {
  width: 100%;
  color: #909399;
  font-size: 12px;
}
</style>
