<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getScript } from '@/api/admin'
import type { ScriptDetail, ScriptRoleInfo, ScriptSoloQuestionInfo } from '@/api/types'
import { formatDateTime } from '@/utils/format'
import {
  scriptClueTypeText,
  scriptDifficultyText,
  scriptGameModeText,
  scriptQuestionTypeText,
  scriptStatusTagType,
  scriptStatusText,
  scriptTypeLabel,
} from '@/utils/script'

const route = useRoute()
const router = useRouter()
const scriptId = computed(() => String(route.params.id || ''))
const loading = ref(false)
const detail = ref<ScriptDetail | null>(null)

const roleMap = computed<Record<string, string>>(() => {
  const map: Record<string, string> = {}
  ;(detail.value?.roles || []).forEach((role) => {
    map[role.key] = role.name
    if (role.id) map[role.id] = role.name
  })
  return map
})

const totalScore = computed(() =>
  (detail.value?.soloQuestions || []).reduce((sum, item) => sum + (item.score || 0), 0),
)

async function load() {
  loading.value = true
  try {
    detail.value = await getScript(scriptId.value)
  } catch {
    router.replace('/scripts')
  } finally {
    loading.value = false
  }
}

function roleContent(role: ScriptRoleInfo, actNo: number): string {
  return role.actContents.find((item) => Number(item.actNo) === actNo)?.content || ''
}

function characterName(key?: string | null): string {
  if (!key) return '-'
  return roleMap.value[key] || key
}

function optionList(question: ScriptSoloQuestionInfo): string {
  if (question.questionType === 'judge') return '正确 / 错误'
  return (question.options || []).map((item) => `${item.key}. ${item.text}`).join('；') || '-'
}

function answerText(question: ScriptSoloQuestionInfo): string {
  if (question.questionType === 'judge') {
    return question.correctAnswer === 'true' ? '正确' : '错误'
  }
  if (Array.isArray(question.correctAnswer)) {
    return question.correctAnswer.join('、') || '-'
  }
  return question.correctAnswer || '-'
}

onMounted(() => {
  if (!scriptId.value) {
    router.replace('/scripts')
    return
  }
  load()
})
</script>

<template>
  <div v-loading="loading" class="script-detail">
    <template v-if="detail">
      <div class="header-sticky">
        <el-card shadow="never" class="header-card">
          <div class="header-row">
          <div class="header-left">
            <el-button link @click="router.push('/scripts')">← 返回列表</el-button>
            <span class="page-title">{{ detail.title }}</span>
            <el-tag :type="detail.gameMode === 'solo' ? 'warning' : 'primary'">
              {{ scriptGameModeText[detail.gameMode] || detail.gameMode }}
            </el-tag>
            <el-tag :type="scriptStatusTagType(detail.status)">
              {{ scriptStatusText[detail.status] || detail.status }}
            </el-tag>
            <el-tag type="info">{{ scriptTypeLabel(detail) }}</el-tag>
            <el-tag type="info">只读查看</el-tag>
          </div>
            <div class="header-actions">
              <el-button @click="router.push('/scripts')">返回列表</el-button>
              <el-button type="primary" @click="router.push(`/scripts/${detail.id}/edit`)">编辑</el-button>
            </div>
          </div>
        </el-card>
      </div>

      <el-card shadow="never" class="content-card">
        <div class="overview">
          <div class="cover-box">
            <el-image
              v-if="detail.coverUrl"
              :src="detail.coverUrl"
              fit="cover"
              class="overview-cover"
              :preview-src-list="[detail.coverUrl]"
              preview-teleported
            />
            <div v-else class="overview-cover cover-empty">暂无封面</div>
          </div>
          <el-descriptions :column="2" border class="overview-desc">
            <el-descriptions-item label="剧本名称">{{ detail.title }}</el-descriptions-item>
            <el-descriptions-item label="副标题">{{ detail.subtitle || '-' }}</el-descriptions-item>
            <el-descriptions-item label="作者">{{ detail.author || '-' }}</el-descriptions-item>
            <el-descriptions-item label="难度">{{ scriptDifficultyText[detail.difficulty] || detail.difficulty }}</el-descriptions-item>
            <el-descriptions-item label="预计时长">{{ detail.durationMinutes }} 分钟</el-descriptions-item>
            <el-descriptions-item v-if="detail.gameMode === 'multi'" label="人数范围">
              {{ detail.minPlayers }}～{{ detail.maxPlayers }} 人（角色 {{ detail.roleCount }} 个）
            </el-descriptions-item>
            <el-descriptions-item v-else label="题目数量">{{ detail.questionCount }} 题，总分 {{ totalScore }} 分</el-descriptions-item>
            <el-descriptions-item v-if="detail.gameMode === 'multi'" label="每幕搜证次数">
              {{ detail.searchPointsPerAct }} 次
            </el-descriptions-item>
            <el-descriptions-item label="标签">{{ (detail.tags || []).join('、') || '-' }}</el-descriptions-item>
            <el-descriptions-item label="发布时间">{{ formatDateTime(detail.publishedAt) }}</el-descriptions-item>
            <el-descriptions-item label="更新时间">{{ formatDateTime(detail.updatedAt) }}</el-descriptions-item>
          </el-descriptions>
        </div>

        <div class="section-grid">
          <div>
            <h3 class="section-title">简介</h3>
            <div class="text-block">{{ detail.summary || '-' }}</div>
          </div>
          <div>
            <h3 class="section-title">{{ detail.gameMode === 'multi' ? '故事背景' : '案情背景' }}</h3>
            <div class="text-block">{{ detail.background || '-' }}</div>
          </div>
          <div>
            <h3 class="section-title">玩家须知</h3>
            <div class="text-block">{{ detail.notice || '-' }}</div>
          </div>
          <div v-if="detail.gameMode === 'multi'">
            <h3 class="section-title">主持提示</h3>
            <div class="text-block">{{ detail.hostGuide || '-' }}</div>
          </div>
        </div>

        <template v-if="detail.gameMode === 'multi'">
          <h2 class="block-title">角色（{{ detail.roles.length }} 个）</h2>
          <el-table :data="detail.roles" border>
            <el-table-column label="角色" width="180">
              <template #default="{ row }">
                {{ row.emoji || '🎭' }} {{ row.name || '未命名角色' }}
              </template>
            </el-table-column>
            <el-table-column prop="publicProfile" label="公开简介" min-width="300" />
            <el-table-column label="答案角色" width="100">
              <template #default="{ row }">
                <el-tag v-if="row.isAnswer" type="danger">是</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="头像 URL" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.avatarUrl || '-' }}</template>
            </el-table-column>
          </el-table>

          <h2 class="block-title">分幕剧情（{{ detail.acts.length }} 幕）</h2>
          <el-empty v-if="!detail.acts.length" description="暂无分幕" />
          <div v-for="act in detail.acts" :key="act.actNo" class="item-card">
            <div class="item-title">第 {{ act.actNo }} 幕 · {{ act.title || '未命名' }}</div>
            <div class="sub-label">公共剧情</div>
            <div class="text-block">{{ act.publicContent || '-' }}</div>
            <template v-if="act.hostTips">
              <div class="sub-label">主持提示（仅房主可见）</div>
              <div class="text-block hint-block">{{ act.hostTips }}</div>
            </template>
            <div class="sub-label">角色本内容</div>
            <div class="role-content-list">
              <div v-for="role in detail.roles" :key="role.key" class="role-content-item">
                <div class="role-content-label">{{ role.emoji || '🎭' }} {{ role.name || '未命名角色' }}</div>
                <div class="text-block">{{ roleContent(role, act.actNo) || '（未填写）' }}</div>
              </div>
            </div>
          </div>

          <h2 class="block-title">线索（{{ detail.clues.length }} 条）</h2>
          <el-empty v-if="!detail.clues.length" description="暂无线索" />
          <el-table v-else :data="detail.clues" border>
            <el-table-column label="幕" width="70">
              <template #default="{ row }">第{{ row.actNo }}幕</template>
            </el-table-column>
            <el-table-column label="类型" width="120">
              <template #default="{ row }">{{ scriptClueTypeText[row.clueType] || row.clueType }}</template>
            </el-table-column>
            <el-table-column label="绑定角色" width="110">
              <template #default="{ row }">
                {{ row.clueType === 'private' ? characterName(row.characterKey || row.characterId) : '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="title" label="标题" min-width="140" />
            <el-table-column prop="content" label="内容" min-width="280" />
            <el-table-column label="线索图片" width="170">
              <template #default="{ row }">
                <div v-if="row.imageUrls && row.imageUrls.length" class="detail-clue-images">
                  <el-image
                    v-for="(url, imgIndex) in row.imageUrls"
                    :key="url + imgIndex"
                    :src="url"
                    fit="cover"
                    class="detail-clue-thumb"
                    :preview-src-list="row.imageUrls"
                    :initial-index="imgIndex"
                    preview-teleported
                  />
                </div>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="搜查对象" width="120">
              <template #default="{ row }">{{ row.searchTarget || '-' }}</template>
            </el-table-column>
            <el-table-column label="搜查上限" width="90">
              <template #default="{ row }">{{ row.clueType === 'searchable' ? row.searchLimit : '-' }}</template>
            </el-table-column>
          </el-table>

          <h2 class="block-title">任务（{{ detail.tasks.length }} 条）</h2>
          <el-empty v-if="!detail.tasks.length" description="暂无任务" />
          <el-table v-else :data="detail.tasks" border>
            <el-table-column label="幕" width="70">
              <template #default="{ row }">第{{ row.actNo }}幕</template>
            </el-table-column>
            <el-table-column label="角色" width="130">
              <template #default="{ row }">{{ characterName(row.characterKey || row.characterId) }}</template>
            </el-table-column>
            <el-table-column prop="title" label="任务标题" min-width="160" />
            <el-table-column prop="description" label="任务说明" min-width="280" />
          </el-table>

          <h2 class="block-title">投票（{{ detail.votes.length }} 道）</h2>
          <el-empty v-if="!detail.votes.length" description="暂无投票题" />
          <el-table v-else :data="detail.votes" border>
            <el-table-column label="幕" width="70">
              <template #default="{ row }">第{{ row.actNo }}幕</template>
            </el-table-column>
            <el-table-column prop="title" label="投票标题" min-width="160" />
            <el-table-column prop="description" label="投票说明" min-width="240" />
            <el-table-column label="允许弃权" width="90">
              <template #default="{ row }">{{ row.allowAbstain ? '是' : '否' }}</template>
            </el-table-column>
            <el-table-column label="指认凶手题" width="110">
              <template #default="{ row }">
                <el-tag v-if="row.isCulpritVote" type="danger">是</el-tag>
                <span v-else>否</span>
              </template>
            </el-table-column>
          </el-table>

          <h2 class="block-title">结局与复盘</h2>
          <div class="section-grid">
            <div class="item-card">
              <div class="item-title">正确结局 · {{ detail.endings.find((item) => item.endingType === 'correct')?.title || '未填写' }}</div>
              <div class="text-block">{{ detail.endings.find((item) => item.endingType === 'correct')?.content || '-' }}</div>
            </div>
            <div class="item-card">
              <div class="item-title">错误结局 · {{ detail.endings.find((item) => item.endingType === 'wrong')?.title || '未填写' }}</div>
              <div class="text-block">{{ detail.endings.find((item) => item.endingType === 'wrong')?.content || '-' }}</div>
            </div>
          </div>
          <h3 class="section-title">完整真相复盘</h3>
          <div class="text-block">{{ detail.truthContent || '-' }}</div>
        </template>

        <template v-else>
          <h2 class="block-title">案情线索（{{ detail.soloClues.length }} 条）</h2>
          <el-empty v-if="!detail.soloClues.length" description="暂无线索" />
          <div v-for="(clue, index) in detail.soloClues" :key="clue.id || index" class="item-card">
            <div class="item-title">线索 {{ index + 1 }} · {{ clue.title || '未填写标题' }}</div>
            <div class="text-block">{{ clue.content || '-' }}</div>
            <div v-if="clue.imageUrls && clue.imageUrls.length" class="detail-clue-images solo">
              <el-image
                v-for="(url, imgIndex) in clue.imageUrls"
                :key="url + imgIndex"
                :src="url"
                fit="cover"
                class="detail-clue-thumb large"
                :preview-src-list="clue.imageUrls"
                :initial-index="imgIndex"
                preview-teleported
              />
            </div>
          </div>

          <h2 class="block-title">题目与解析（{{ detail.soloQuestions.length }} 题，共 {{ totalScore }} 分）</h2>
          <el-empty v-if="!detail.soloQuestions.length" description="暂无题目" />
          <div v-for="(question, index) in detail.soloQuestions" :key="question.id || index" class="item-card">
            <div class="item-title">
              第 {{ index + 1 }} 题
              <el-tag type="info" size="small">{{ scriptQuestionTypeText[question.questionType] || question.questionType }}</el-tag>
              <el-tag type="info" size="small">{{ question.score }} 分</el-tag>
            </div>
            <div class="sub-label">题干</div>
            <div class="text-block">{{ question.prompt || '-' }}</div>
            <div class="sub-label">选项</div>
            <div class="text-block">{{ optionList(question) }}</div>
            <div class="sub-label">正确答案</div>
            <div class="text-block"><strong>{{ answerText(question) }}</strong></div>
            <div class="sub-label">答案解析</div>
            <div class="text-block">{{ question.explanation || '-' }}</div>
          </div>

          <h2 class="block-title">完整真相</h2>
          <div class="text-block">{{ detail.truthContent || '-' }}</div>
        </template>
      </el-card>
    </template>
  </div>
</template>

<style scoped>
.script-detail {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.header-sticky {
  flex: 0 0 auto;
  background: #f5f7fa;
}
.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}
.header-actions {
  display: flex;
  gap: 8px;
}
.content-card {
  flex: 1;
  min-height: 0;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
}
.content-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}
.overview {
  display: flex;
  gap: 20px;
  align-items: flex-start;
  flex-wrap: wrap;
}
.cover-box {
  width: 280px;
  height: 158px;
  border-radius: 6px;
  overflow: hidden;
  border: 1px solid #ebeef5;
  background: #f5f7fa;
  flex-shrink: 0;
}
.overview-cover {
  width: 280px;
  height: 158px;
  display: block;
}
.cover-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #a8abb2;
  font-size: 13px;
}
.overview-desc {
  flex: 1;
  min-width: 480px;
}
.section-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 18px;
}
.section-title {
  margin: 18px 0 8px;
  font-size: 15px;
  color: #303133;
}
.block-title {
  margin: 26px 0 12px;
  padding-left: 10px;
  border-left: 3px solid #409eff;
  font-size: 16px;
  color: #303133;
}
.text-block {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.8;
  color: #606266;
  background: #fafafa;
  border: 1px solid #f0f2f5;
  border-radius: 4px;
  padding: 10px 12px;
  min-height: 20px;
}
.hint-block {
  background: #fdf6ec;
  border-color: #faecd8;
}
.item-card {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 14px 16px;
  margin-bottom: 12px;
  background: #fff;
}
.item-title {
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.sub-label {
  margin: 10px 0 5px;
  font-size: 13px;
  color: #909399;
  font-weight: 600;
}
.role-content-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.role-content-item {
  border: 1px dashed #dcdfe6;
  border-radius: 6px;
  padding: 10px 12px;
}
.role-content-label {
  font-size: 13px;
  color: #606266;
  margin-bottom: 6px;
  font-weight: 600;
}
.detail-clue-images {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.detail-clue-images.solo {
  margin-top: 10px;
}
.detail-clue-thumb {
  width: 48px;
  height: 48px;
  border-radius: 4px;
  background: #f5f7fa;
}
.detail-clue-thumb.large {
  width: 120px;
  height: 120px;
}
</style>
