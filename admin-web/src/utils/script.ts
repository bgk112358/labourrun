import { ElMessage, ElMessageBox } from 'element-plus'
import { h } from 'vue'

export const scriptGameModeText: Record<string, string> = {
  multi: '多人剧本',
  solo: '单人推理',
}

export const scriptDifficultyText: Record<string, string> = {
  easy: '简单',
  medium: '中等',
  hard: '困难',
}

export const scriptStatusText: Record<string, string> = {
  draft: '草稿',
  published: '已发布',
  offline: '已下架',
}

export const scriptClueTypeText: Record<string, string> = {
  public: '公共线索',
  searchable: '可搜证线索',
  private: '角色私密线索',
}

export const scriptQuestionTypeText: Record<string, string> = {
  single: '单选',
  multiple: '多选',
  judge: '判断',
}

export const scriptRoomStatusText: Record<string, string> = {
  waiting: '等待中',
  playing: '游戏中',
  finished: '已结束',
  dissolved: '已解散',
}

export const scriptPhaseText: Record<string, string> = {
  lobby: '大厅',
  reading: '阅读剧情',
  search: '搜证',
  discussion: '讨论',
  voting: '投票',
  reveal: '揭晓',
}

export function scriptStatusTagType(status: string): 'success' | 'info' | 'warning' | 'danger' | 'primary' {
  if (status === 'published') return 'success'
  if (status === 'offline') return 'warning'
  if (status === 'draft') return 'info'
  return 'info'
}

export function scriptRoomStatusTagType(status: string): 'success' | 'info' | 'warning' | 'danger' | 'primary' {
  if (status === 'playing') return 'success'
  if (status === 'waiting') return 'warning'
  if (status === 'dissolved') return 'danger'
  return 'info'
}

export function scriptTypeLabel(row: { gameMode: string; roleCount?: number; minPlayers?: number; maxPlayers?: number; questionCount?: number }): string {
  if (row.gameMode === 'solo') return `单人推理${row.questionCount ? ` · ${row.questionCount}题` : ''}`
  if (row.roleCount) return `多人 · ${row.roleCount}人本`
  if (row.minPlayers && row.maxPlayers) return `多人 · ${row.minPlayers}-${row.maxPlayers}人`
  return '多人剧本'
}

export function showPublishError(error: unknown): void {
  const err = error as { message?: string; data?: { errors?: string[] } } | null
  const errors = err?.data?.errors
  if (Array.isArray(errors) && errors.length) {
    void ElMessageBox.alert(
      h(
        'div',
        { style: 'max-height: 360px; overflow: auto; line-height: 1.9;' },
        errors.map((message, index) => h('div', `${index + 1}. ${message}`)),
      ),
      '剧本发布校验失败',
      { confirmButtonText: '知道了' },
    )
    return
  }
  ElMessage.error(err?.message || '发布失败')
}
