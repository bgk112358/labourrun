<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)
const form = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

onMounted(() => {
  if (!auth.isLoggedIn) {
    router.replace('/login')
  }
})

async function submit() {
  if (!form.oldPassword || !form.newPassword) {
    ElMessage.warning('请输入原密码和新密码')
    return
  }
  if (form.newPassword.length < 8) {
    ElMessage.warning('新密码至少 8 位')
    return
  }
  if (form.newPassword !== form.confirmPassword) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  loading.value = true
  try {
    await auth.changePassword(form.oldPassword, form.newPassword)
    ElMessage.success('密码已修改')
    router.push('/dashboard')
  } finally {
    loading.value = false
  }
}

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="password-page">
    <el-card class="password-card">
      <div class="title">修改初始密码</div>
      <div class="subtitle">首次登录需要修改密码后才能进入后台</div>
      <el-form label-position="top" @keyup.enter="submit">
        <el-form-item label="原密码">
          <el-input v-model="form.oldPassword" type="password" show-password placeholder="请输入初始密码" />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="form.newPassword" type="password" show-password placeholder="至少 8 位" />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="form.confirmPassword" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" @click="submit">
          修改并进入后台
        </el-button>
        <el-button link class="logout" @click="logout">退出登录</el-button>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.password-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1f2d3d 0%, #409eff 100%);
}
.password-card {
  width: 400px;
  padding: 12px 8px;
}
.title {
  font-size: 24px;
  font-weight: 600;
  text-align: center;
}
.subtitle {
  color: #909399;
  text-align: center;
  margin: 8px 0 24px;
}
.submit {
  width: 100%;
}
.logout {
  width: 100%;
  margin-top: 12px;
}
</style>
