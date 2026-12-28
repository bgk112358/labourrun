<script setup lang="ts">
import {
  ArrowLeft,
  Calendar,
  Clock,
  Document,
  Location,
  Setting,
  Tickets,
  User,
} from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getActivity, getForms } from '@/api/admin'
import type { ActivityDetail, FormField, FormInfo, SessionInfo } from '@/api/types'
import {
  adminActivityStatusText,
  adminActivityStatusType,
  displayStatusText,
  formatDateTime,
  formatMoney,
  methodText,
  modeText,
} from '@/utils/format'

const route = useRoute()
const router = useRouter()
const activityId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const activity = ref<ActivityDetail | null>(null)
const forms = ref<FormInfo[]>([])
const sessionCollapse = ref<string[]>([])

const submitListVisibilityText: Record<string, string> = {
  hidden: '隐藏（仅管理员可见）',
  avatar_nickname: '人数头像和昵称',
  avatar: '人数和头像',
  count: '人数',
}

const fieldTypeText: Record<string, string> = {
  text: '单行文本',
  textarea: '多行文本',
  number: '数字',
  phone: '手机号',
  idcard: '身份证',
  date: '日期',
  datetime: '日期时间',
  radio: '单选',
  checkbox: '多选',
  select: '下拉选择',
  image: '图片上传',
  file: '附件上传',
  region: '地区选择',
  description: '说明文字',
  agreement: '协议勾选',
}

const formStatusText: Record<string, string> = {
  draft: '草稿',
  published: '已发布',
}

const sessionStatusText: Record<string, string> = {
  available: '可报名',
  full: '已满',
  waitlist: '可候补',
  closed: '已关闭',
}

const statusText = computed(() => {
  if (!activity.value) return ''
  return (
    adminActivityStatusText[activity.value.adminStatus] ||
    activity.value.adminStatusText ||
    activity.value.adminStatus
  )
})

const categoryName = computed(() => activity.value?.category?.name || '-')

const timePoints = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '报名开始', value: item.signupStartAt },
    { label: '报名截止', value: item.signupEndAt },
    { label: '活动开始', value: item.startAt },
    { label: '活动结束', value: item.endAt },
  ]
})

const overviewFields = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '活动类型', value: categoryName.value },
    { label: '活动场次', value: item.sessions.length ? `${item.sessions.length} 个` : '不设场次' },
    { label: '创建人', value: item.createdBy?.name || '-' },
    { label: '发布时间', value: formatDateTime(item.publishedAt) },
  ]
})

const locationFields = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '地点名称', value: item.location.name || '-' },
    { label: '详细地址', value: item.location.address || '-' },
  ]
})

const ruleFields = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '报名模式', value: modeText[item.registrationMode] || item.registrationMode },
    { label: '总名额', value: item.quota === null ? '不限' : String(item.quota) },
    { label: '剩余名额', value: item.remaining === null ? '不限' : String(item.remaining) },
    {
      label: '场次名额',
      value: item.hasSessions ? '按场次独立计算' : '按活动总名额计算',
    },
    { label: '报名费用', value: formatFee(item.fee) },
    { label: '允许候补', value: item.waitlistEnabled ? '是' : '否' },
    { label: '待审核占名额', value: item.pendingOccupiesQuota ? '是' : '否' },
    {
      label: '同一微信号可报名人数',
      value: `${item.maxRegistrationsPerUser || 1} 人`,
    },
    {
      label: '已提交列表和数量',
      value:
        submitListVisibilityText[item.submitListVisibility || 'hidden'] ||
        '隐藏（仅管理员可见）',
    },
    { label: '支付超时', value: `${item.paymentTimeoutMinutes} 分钟` },
    { label: '提醒提前', value: item.remindBeforeMinutes ? `${item.remindBeforeMinutes} 分钟` : '不提醒' },
  ]
})

const checkinFields = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '开启签到', value: item.checkin.enabled ? '是' : '否' },
    {
      label: '签到方式',
      value:
        (item.checkin.methods || []).map((method) => methodText[method] || method).join('、') ||
        '未设置',
    },
    {
      label: '签到窗口',
      value: item.checkin.enabled
        ? `开始前 ${item.checkin.beforeMinutes} 分钟，结束后 ${item.checkin.afterMinutes} 分钟`
        : '-',
    },
    {
      label: '定位半径',
      value: item.checkin.radius ? `${item.checkin.radius} 米` : '-',
    },
  ]
})

const submitDisplayTimingText = computed(() => {
  const timing = activity.value?.submitDisplayTiming || 'after_submit'
  return timing === 'after_approved' ? '报名成功后展示' : '提交后展示'
})

const plainSubmitDisplayContent = computed(() => {
  const content = activity.value?.submitDisplayContent
  if (!content) return ''
  const withBreaks = content.replace(/<br\s*\/?>/gi, '\n').replace(/<\/p>/gi, '\n')
  const doc = new DOMParser().parseFromString(withBreaks, 'text/html')
  return (doc.body.textContent || '').replace(/\n{3,}/g, '\n\n').trim()
})

const moreFields = computed(() => {
  const item = activity.value
  if (!item) return []
  return [
    { label: '活动编号', value: item.id },
    { label: '活动版本', value: `v${item.version}` },
    { label: '纬度', value: item.location.latitude ?? '-' },
    { label: '经度', value: item.location.longitude ?? '-' },
    { label: '分享标题', value: item.share.title || '-' },
    { label: '分享图 URL', value: item.share.imageUrl || '-' },
    { label: '排序', value: String(item.sort) },
    { label: '浏览量', value: String(item.viewCount) },
    { label: '创建时间', value: formatDateTime(item.createdAt) },
    { label: '更新时间', value: formatDateTime(item.updatedAt) },
  ]
})

const plainContent = computed(() => {
  const content = activity.value?.content
  if (!content) return ''
  const withBreaks = content.replace(/<br\s*\/?>/gi, '\n').replace(/<\/p>/gi, '\n')
  const doc = new DOMParser().parseFromString(withBreaks, 'text/html')
  return (doc.body.textContent || '').replace(/\n{3,}/g, '\n\n').trim()
})

function formatFee(fee: number): string {
  return fee > 0 ? `¥${formatMoney(fee)}` : '免费'
}

function mapPreviewUrl(
  latitude?: number | null,
  longitude?: number | null,
  name?: string | null,
): string {
  if (latitude === null || latitude === undefined || longitude === null || longitude === undefined) {
    return ''
  }
  return `https://uri.amap.com/marker?position=${longitude},${latitude}&name=${encodeURIComponent(name || '活动地点')}&coordinate=gaode&callnative=1`
}

function sessionPercent(session: SessionInfo): number {
  if (!session.quota) return 0
  return Math.min(100, Math.round((session.approvedCount / session.quota) * 100))
}

function sessionStatusType(status: string): string {
  if (status === 'available') return 'success'
  if (status === 'waitlist') return 'warning'
  if (status === 'full') return 'danger'
  return 'info'
}

function fieldOptions(field: FormField): string {
  return (field.options || []).map((option) => option.label).join(' / ') || '-'
}

async function load() {
  if (!activityId.value) return
  loading.value = true
  try {
    const [detail, formList] = await Promise.all([
      getActivity(activityId.value),
      getForms(),
    ])
    activity.value = detail
    forms.value = formList
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div v-loading="loading" class="activity-detail">
    <div class="page-bar">
      <el-button text @click="router.push('/activities')">
        <el-icon><ArrowLeft /></el-icon>
        <span>返回活动列表</span>
      </el-button>
      <span class="readonly-badge">只读详情</span>
    </div>

    <template v-if="activity">
      <section class="hero-card">
        <div class="hero-cover">
          <el-image
            v-if="activity.coverUrl"
            :src="activity.coverUrl"
            :preview-src-list="[activity.coverUrl]"
            fit="cover"
          />
          <div v-else class="cover-empty">暂无封面</div>
        </div>
        <div class="hero-main">
          <div class="hero-kicker">
            <span class="category-pill">{{ categoryName }}</span>
            <el-tag :type="adminActivityStatusType(activity.adminStatus)">
              {{ statusText }}
            </el-tag>
            <span class="display-status">
              小程序展示：{{ displayStatusText[activity.displayStatus] || activity.displayStatus }}
            </span>
          </div>
          <h1 class="hero-title">{{ activity.title }}</h1>
          <p v-if="activity.subtitle" class="hero-subtitle">{{ activity.subtitle }}</p>
          <p class="hero-summary">{{ activity.summary || '暂无活动简介' }}</p>

          <div class="hero-facts">
            <div class="fact">
              <el-icon><Calendar /></el-icon>
              <div>
                <span>活动时间</span>
                <strong>
                  {{ formatDateTime(activity.startAt) }} 至 {{ formatDateTime(activity.endAt) }}
                </strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><Location /></el-icon>
              <div>
                <span>活动地点</span>
                <strong>{{ activity.location.name || '-' }}</strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><Clock /></el-icon>
              <div>
                <span>报名截止</span>
                <strong>{{ formatDateTime(activity.signupEndAt) }}</strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><User /></el-icon>
              <div>
                <span>主办方</span>
                <strong>{{ activity.organizer || '-' }}</strong>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="stats-strip">
        <div class="stat-block">
          <span>名额占用</span>
          <strong>
            {{ activity.approvedCount }}
            <small v-if="activity.quota !== null">/ {{ activity.quota }}</small>
          </strong>
          <em>剩余 {{ activity.remaining === null ? '不限' : activity.remaining }}</em>
        </div>
        <div class="stat-block">
          <span>总报名</span>
          <strong>{{ activity.stats?.totalCount || 0 }}</strong>
          <em>含全部状态</em>
        </div>
        <div class="stat-block">
          <span>待审核</span>
          <strong>{{ activity.stats?.pendingCount || 0 }}</strong>
          <em>需要处理</em>
        </div>
        <div class="stat-block">
          <span>候补中</span>
          <strong>{{ activity.stats?.waitlistedCount || 0 }}</strong>
          <em>等待名额</em>
        </div>
        <div class="stat-block">
          <span>已签到</span>
          <strong>{{ activity.stats?.checkedInCount || 0 }}</strong>
          <em>现场签到</em>
        </div>
      </section>

      <div class="detail-flat">
          <div class="section-grid">
            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Document /></el-icon>
                <span>活动信息</span>
              </div>
              <div class="field-grid">
                <div v-for="field in overviewFields" :key="field.label" class="field-row">
                  <span>{{ field.label }}</span>
                  <strong>{{ field.value }}</strong>
                </div>
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Document /></el-icon>
                <span>活动介绍</span>
              </div>
              <p v-if="plainContent" class="content-text">{{ plainContent }}</p>
              <div v-else class="empty-text">未填写活动详情</div>
              <div v-if="activity.images.length" class="gallery">
                <el-image
                  v-for="(image, index) in activity.images"
                  :key="image"
                  :src="image"
                  :preview-src-list="activity.images"
                  :initial-index="index"
                  fit="contain"
                />
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Calendar /></el-icon>
                <span>时间安排</span>
              </div>
              <div class="time-list">
                <div v-for="point in timePoints" :key="point.label" class="time-row">
                  <span class="time-dot"></span>
                  <div>
                    <span>{{ point.label }}</span>
                    <strong>{{ formatDateTime(point.value) }}</strong>
                  </div>
                </div>
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Location /></el-icon>
                <span>地点</span>
              </div>
              <div class="field-grid">
                <div v-for="field in locationFields" :key="field.label" class="field-row">
                  <span>{{ field.label }}</span>
                  <strong>{{ field.value }}</strong>
                </div>
              </div>
              <a
                v-if="mapPreviewUrl(activity.location.latitude, activity.location.longitude, activity.location.name)"
                :href="mapPreviewUrl(activity.location.latitude, activity.location.longitude, activity.location.name)"
                target="_blank"
                rel="noopener"
                class="location-map-link"
              >
                在地图中查看
              </a>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Tickets /></el-icon>
                <span>报名规则</span>
              </div>
              <div class="field-grid">
                <div v-for="field in ruleFields" :key="field.label" class="field-row">
                  <span>{{ field.label }}</span>
                  <strong>{{ field.value }}</strong>
                </div>
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Setting /></el-icon>
                <span>签到设置</span>
              </div>
              <div class="field-grid">
                <div v-for="field in checkinFields" :key="field.label" class="field-row">
                  <span>{{ field.label }}</span>
                  <strong>{{ field.value }}</strong>
                </div>
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><Document /></el-icon>
                <span>提交后展示</span>
              </div>
              <div class="field-grid">
                <div class="field-row">
                  <span>展示时机</span>
                  <strong>{{ submitDisplayTimingText }}</strong>
                </div>
              </div>
              <p v-if="plainSubmitDisplayContent" class="content-text">{{ plainSubmitDisplayContent }}</p>
              <div v-else class="empty-text">未填写图文说明</div>
              <div v-if="activity.submitDisplayImages?.length" class="gallery">
                <el-image
                  v-for="(image, index) in activity.submitDisplayImages"
                  :key="image"
                  :src="image"
                  :preview-src-list="activity.submitDisplayImages"
                  :initial-index="index"
                  fit="cover"
                />
              </div>
            </section>

            <section class="info-card wide">
              <div class="card-head">
                <el-icon><User /></el-icon>
                <span>联系方式</span>
              </div>
              <div class="contact-block">
                <div class="contact-avatar">{{ (activity.organizer || '活').slice(0, 1) }}</div>
                <div>
                  <strong>{{ activity.organizer || '未填写主办方' }}</strong>
                  <span>{{ activity.contactName || '未填写联系人' }}</span>
                  <span>{{ activity.contactPhone || '未填写联系电话' }}</span>
                </div>
              </div>
            </section>
          </div>

          <el-collapse class="more-settings">
            <el-collapse-item title="更多设置（技术字段）" name="more">
              <div class="field-grid">
                <div v-for="field in moreFields" :key="field.label" class="field-row">
                  <span>{{ field.label }}</span>
                  <strong>{{ field.value }}</strong>
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>

        <el-collapse v-model="sessionCollapse" class="flat-collapse session-collapse">
          <el-collapse-item name="sessions">
            <template #title>
              <div class="collapse-title">
                <el-icon><Tickets /></el-icon>
                <span class="collapse-name">场次安排</span>
                <el-tag size="small" :type="activity.sessions.length ? 'success' : 'info'">
                  {{ activity.sessions.length ? `已设置 ${activity.sessions.length} 个场次` : '不设场次' }}
                </el-tag>
                <span class="collapse-tip">点击{{ sessionCollapse.includes('sessions') ? '收起' : '展开' }}</span>
              </div>
            </template>
            <div class="collapse-content">
            <el-empty
              v-if="!activity.sessions.length"
              description="该活动不设场次"
              :image-size="80"
            />
            <el-table v-else :data="activity.sessions" class="detail-table">
              <el-table-column label="场次名称" min-width="180">
                <template #default="{ row }">
                  <span class="session-name">
                    <span class="time-dot"></span>
                    {{ row.name }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="时间" min-width="230">
                <template #default="{ row }">
                  {{ formatDateTime(row.startAt) }} 至 {{ formatDateTime(row.endAt) }}
                </template>
              </el-table-column>
              <el-table-column label="地点" min-width="140">
                <template #default="{ row }">{{ row.locationName || activity.location.name }}</template>
              </el-table-column>
              <el-table-column label="名额" min-width="160">
                <template #default="{ row }">
                  <div class="quota-cell">
                    <el-progress
                      :percentage="sessionPercent(row)"
                      :stroke-width="6"
                      :show-text="false"
                    />
                    <span>{{ row.approvedCount }} / {{ row.quota }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="sessionStatusType(row.registrationStatus)" size="small">
                    {{ sessionStatusText[row.registrationStatus] || row.registrationStatus }}
                  </el-tag>
                </template>
              </el-table-column>
            </el-table>
            </div>
          </el-collapse-item>
        </el-collapse>

          <section v-for="form in forms" :key="form.formId || form.title" class="tab-card form-card">
            <div class="card-head">
              <el-icon><Document /></el-icon>
              <span>{{ form.title || '报名表单' }}</span>
              <el-tag size="small" type="info">v{{ form.version }}</el-tag>
            </div>
            <p v-if="form.description" class="form-description">{{ form.description }}</p>
            <el-empty
              v-if="!form.fields?.length"
              description="暂无报名表单字段"
              :image-size="80"
            />
            <el-table v-else :data="form.fields" class="detail-table">
              <el-table-column prop="label" label="字段名称" min-width="180" />
              <el-table-column label="类型" width="120">
                <template #default="{ row }">
                  {{ fieldTypeText[row.type] || row.type }}
                </template>
              </el-table-column>
              <el-table-column label="必填" width="80">
                <template #default="{ row }">
                  <el-tag v-if="row.required" size="small" type="danger">必填</el-tag>
                  <span v-else class="muted">否</span>
                </template>
              </el-table-column>
              <el-table-column label="选项" min-width="180">
                <template #default="{ row }">{{ fieldOptions(row) }}</template>
              </el-table-column>
              <el-table-column label="帮助说明" min-width="160">
                <template #default="{ row }">{{ row.helpText || '-' }}</template>
              </el-table-column>
            </el-table>
          </section>
          <section v-if="!forms.length" class="tab-card form-card">
            <div class="card-head">
              <el-icon><Document /></el-icon>
              <span>报名表单</span>
            </div>
            <el-empty description="暂无报名表单" :image-size="80" />
          </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.activity-detail {
  --brand: #409eff;
  --brand-soft: #ecf5ff;
  --line: #e4e9f0;
  --muted: #8b9098;
}

.page-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.page-bar :deep(.el-button) {
  color: #5f646b;
  padding-left: 0;
}

.readonly-badge {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  color: var(--brand);
  background: var(--brand-soft);
  font-size: 12px;
  font-weight: 600;
}

.hero-card {
  display: flex;
  align-items: flex-start;
  gap: 24px;
  padding: 24px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: linear-gradient(135deg, #ffffff 0%, #f4f9ff 100%);
  box-shadow: 0 10px 28px rgba(64, 158, 255, 0.06);
}

.hero-cover {
  flex: 0 0 520px;
  width: 520px;
  height: auto;
  aspect-ratio: 3 / 2;
  align-self: flex-start;
  overflow: hidden;
  border-radius: 10px;
  background: #f0f6fc;
}

.hero-cover :deep(.el-image) {
  width: 100%;
  height: 100%;
}

.cover-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #9fb6cc;
  font-size: 13px;
}

.hero-main {
  flex: 1;
  min-width: 0;
}

.hero-kicker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.category-pill {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  color: var(--brand);
  background: var(--brand-soft);
  font-size: 12px;
  font-weight: 600;
}

.display-status {
  color: var(--muted);
  font-size: 12px;
}

.hero-title {
  margin: 0;
  color: #1f2329;
  font-size: 28px;
  font-weight: 700;
  line-height: 1.35;
  letter-spacing: 0.5px;
}

.hero-subtitle {
  margin: 8px 0 0;
  color: #5c6168;
  font-size: 15px;
}

.hero-summary {
  max-width: 760px;
  margin: 14px 0 0;
  color: #6b7078;
  font-size: 14px;
  line-height: 1.75;
}

.hero-facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 20px;
  margin-top: 20px;
}

.fact {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid #e8f1fb;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.75);
}

.fact :deep(.el-icon) {
  margin-top: 2px;
  color: var(--brand);
}

.fact span {
  display: block;
  margin-bottom: 3px;
  color: var(--muted);
  font-size: 12px;
}

.fact strong {
  color: #303133;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.stats-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0;
}

.stat-block {
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fff;
}

.stat-block > span {
  color: var(--muted);
  font-size: 12px;
}

.stat-block strong {
  display: block;
  margin-top: 6px;
  color: var(--brand);
  font-size: 24px;
  line-height: 1;
}

.stat-block small {
  margin-left: 2px;
  color: #5a8cc7;
  font-size: 13px;
}

.stat-block em {
  display: block;
  margin-top: 6px;
  color: #a0a4aa;
  font-size: 12px;
  font-style: normal;
}

.detail-flat {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 8px;
}

.detail-flat .more-settings {
  margin-top: 0;
}

.flat-collapse {
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(31, 35, 41, 0.03);
  overflow: hidden;
}

.flat-collapse :deep(.el-collapse-item__header) {
  height: 56px;
  padding: 0 20px;
  border-bottom: none;
  background: #fff;
}

.flat-collapse :deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

.flat-collapse :deep(.el-collapse-item__content) {
  padding: 0 20px 20px;
}

.collapse-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  color: #303133;
  font-size: 15px;
  font-weight: 600;
}

.collapse-title :deep(.el-icon) {
  color: var(--brand);
}

.collapse-tip {
  margin-left: auto;
  margin-right: 12px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 400;
}

.form-card {
  width: 100%;
  box-sizing: border-box;
}

.section-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.info-card,
.tab-card {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(31, 35, 41, 0.03);
}

.info-card.wide {
  grid-column: 1 / -1;
}

.card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid #eef2f7;
  color: #303133;
  font-size: 16px;
  font-weight: 600;
}

.card-head :deep(.el-icon) {
  color: var(--brand);
}

.head-count {
  margin-left: 2px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 400;
}

.field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 24px;
}

.field-row span {
  display: block;
  margin-bottom: 4px;
  color: var(--muted);
  font-size: 12px;
}

.field-row strong {
  display: block;
  color: #303133;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.6;
  word-break: break-all;
}

.location-map-link {
  display: inline-block;
  margin-top: 14px;
  color: var(--brand);
  font-size: 13px;
  text-decoration: none;
}

.location-map-link:hover {
  text-decoration: underline;
}

.time-list {
  display: grid;
  gap: 14px;
}

.time-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.time-dot {
  flex: 0 0 auto;
  width: 8px;
  height: 8px;
  margin-top: 7px;
  border-radius: 50%;
  background: var(--brand);
  box-shadow: 0 0 0 4px var(--brand-soft);
}

.time-row span {
  display: block;
  margin-bottom: 4px;
  color: var(--muted);
  font-size: 12px;
}

.time-row strong {
  color: #303133;
  font-size: 14px;
  font-weight: 600;
}

.contact-block {
  display: flex;
  align-items: center;
  gap: 14px;
}

.contact-avatar {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  color: #fff;
  background: linear-gradient(135deg, #409eff, #79bbff);
  font-size: 18px;
  font-weight: 700;
}

.contact-block strong,
.contact-block span {
  display: block;
}

.contact-block strong {
  color: #303133;
  font-size: 14px;
}

.contact-block span {
  margin-top: 4px;
  color: var(--muted);
  font-size: 12px;
}

.content-text {
  margin: 0;
  color: #4e535a;
  font-size: 14px;
  line-height: 1.9;
  white-space: pre-wrap;
}

.empty-text {
  padding: 24px 0;
  color: #b0b4ba;
  font-size: 13px;
  text-align: center;
}

.gallery {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
}

.gallery :deep(.el-image) {
  width: 120px;
  height: 80px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 8px;
}

.more-settings {
  margin-top: 16px;
  padding: 0 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
}

.more-settings :deep(.el-collapse-item__header) {
  color: #5f646b;
  font-size: 14px;
  font-weight: 500;
}

.more-settings :deep(.el-collapse-item__content) {
  padding-bottom: 20px;
}

.tab-card {
  min-height: 180px;
}

.detail-table {
  --el-table-border-color: #e8f1fb;
  --el-table-header-bg-color: #f5f9ff;
  --el-table-row-hover-bg-color: #f4f9ff;
}

.session-name {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: #303133;
  font-weight: 500;
}

.session-name .time-dot {
  margin-top: 0;
}

.quota-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.quota-cell :deep(.el-progress) {
  flex: 1;
}

.quota-cell :deep(.el-progress-bar__outer) {
  background: #e8f1fb;
}

.quota-cell :deep(.el-progress-bar__inner) {
  background: var(--brand);
}

.quota-cell > span {
  flex: 0 0 auto;
  color: var(--muted);
  font-size: 12px;
}

.form-description {
  margin: -2px 0 16px;
  color: #6b7078;
  font-size: 13px;
  line-height: 1.7;
}

.muted {
  color: #a0a4aa;
}

code {
  padding: 2px 6px;
  border-radius: 4px;
  color: #2f6fb3;
  background: #f0f7ff;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
}

@media (max-width: 1280px) {
  .hero-card {
    flex-direction: column;
  }

  .hero-cover {
    flex-basis: auto;
    width: 100%;
    max-width: 520px;
  }

  .stats-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .section-grid,
  .hero-facts,
  .field-grid {
    grid-template-columns: 1fr;
  }

  .info-card.wide {
    grid-column: auto;
  }
}
</style>
