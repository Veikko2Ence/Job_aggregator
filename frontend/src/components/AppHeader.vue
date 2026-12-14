<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { user, request, restoreSession } from '../api/session'

import brandMark from '../assets/jobagg-mark.jpg'

const router = useRouter()
const dropdown = ref(null)
function closeMenu() {
  if (dropdown.value) dropdown.value.open = false
}
const error = ref('')
onMounted(() => restoreSession().catch(() => { error.value = 'Не удалось проверить вход.' }))
async function logout() {
  try {
    await request('/auth/logout', {})
    user.value = null
    error.value = ''
    await router.push('/')
  } catch {
    error.value = 'Не удалось выйти. Попробуйте ещё раз.'
  }
}
</script>

<template>
  <header class="top">
    <div class="shell top-inner">
      <RouterLink class="brand" to="/">
        <img :src="brandMark" alt="" width="38" height="38">
        <span>JobAgg</span>
      </RouterLink>
      <RouterLink class="catalog-link" to="/">Каталог</RouterLink>
      <RouterLink v-if="user?.role === 'applicant'" class="catalog-link" to="/favorites">Избранное</RouterLink>
      <details v-if="user" ref="dropdown" class="account" @focusout="!$event.currentTarget.contains($event.relatedTarget) && closeMenu()" @keydown.esc="closeMenu(); dropdown.querySelector('summary').focus()">
        <summary>{{ user.display_name || user.email }}</summary>
        <div class="account-menu">
          <RouterLink to="/profile" @click="closeMenu">Профиль</RouterLink>
          <button type="button" @click="logout">Выйти</button>
        </div>
      </details>
      <div v-else class="auth-actions">
        <RouterLink class="header-login" to="/login">Войти</RouterLink>
        <RouterLink class="header-register" to="/register">Регистрация</RouterLink>
      </div>
      <span v-if="error" role="alert">{{ error }}</span>
    </div>
  </header>
</template>

<style scoped>
.account { position: relative; margin-left: auto; min-width: 0; }
.account summary { cursor: pointer; color: var(--text); overflow: hidden; white-space: nowrap; text-overflow: ellipsis; padding: 12px 0; }
.account summary::after { content: ' ▾'; color: var(--muted); }
.account-menu { position: absolute; z-index: 3; right: 0; top: 100%; display: grid; min-width: 150px; padding: 5px; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; }
.account-menu > * { background: transparent; color: var(--text); text-align: left; padding: 10px 12px; font: inherit; }
.account-menu > *:hover { color: var(--accent); }
</style>
