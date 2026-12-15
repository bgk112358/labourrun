import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { changeMyPassword, getMe, login as apiLogin } from '@/api/admin'
import { PROFILE_KEY, TOKEN_KEY } from '@/api/http'
import type { AdminProfile } from '@/api/types'

function readProfile(): AdminProfile | null {
  try {
    const raw = localStorage.getItem(PROFILE_KEY)
    return raw ? (JSON.parse(raw) as AdminProfile) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  const admin = ref<AdminProfile | null>(readProfile())
  const isLoggedIn = computed(() => Boolean(token.value))

  async function login(username: string, password: string) {
    const result = await apiLogin(username, password)
    token.value = result.token
    admin.value = result.admin
    localStorage.setItem(TOKEN_KEY, result.token)
    localStorage.setItem(PROFILE_KEY, JSON.stringify(result.admin))
    return result
  }

  async function refreshProfile() {
    if (!token.value) return
    admin.value = await getMe()
    localStorage.setItem(PROFILE_KEY, JSON.stringify(admin.value))
  }

  async function changePassword(oldPassword: string, newPassword: string) {
    const result = await changeMyPassword(oldPassword, newPassword)
    token.value = result.token
    admin.value = result.admin
    localStorage.setItem(TOKEN_KEY, result.token)
    localStorage.setItem(PROFILE_KEY, JSON.stringify(result.admin))
    return result
  }

  function logout() {
    token.value = ''
    admin.value = null
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(PROFILE_KEY)
  }

  return { token, admin, isLoggedIn, login, refreshProfile, changePassword, logout }
})
