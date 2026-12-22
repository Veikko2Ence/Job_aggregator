<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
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
const unread = ref(0)
async function updateUnread() {
  const account = user.value
  if (account?.role !== 'applicant') {
    unread.value = 0
    return
  }
  try {
    const data = await request('/notifications?page_size=1')
    if (account === user.value) unread.value = data.unread_count
  } catch {
    unread.value = 0
  }
}
watch(() => user.value?.id, updateUnread)
const timer = setInterval(updateUnread, 60000)
window.addEventListener('jobagg:notifications-changed', updateUnread)
onUnmounted(() => {
  clearInterval(timer)
  window.removeEventListener('jobagg:notifications-changed', updateUnread)
})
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
      <nav v-if="user?.role === 'applicant'" class="admin-links">
        <RouterLink to="/favorites">Избранное</RouterLink>
        <RouterLink to="/history">История поиска</RouterLink>
        <RouterLink to="/notifications">Уведомления <span v-if="unread" class="count">{{ unread }}</span></RouterLink>
      </nav>
      <nav v-if="user?.role === 'admin'" class="admin-links">
        <RouterLink to="/admin/vacancies">Модерация</RouterLink>
        <RouterLink to="/admin">Источники</RouterLink>
        <RouterLink to="/admin/runs">Журнал сбора</RouterLink>
      </nav>
      <details v-if="user" ref="dropdown" class="account" @focusout="!$event.currentTarget.contains($event.relatedTarget) && closeMenu()" @keydown.esc="closeMenu(); dropdown.querySelector('summary').focus()">
        <summary>{{ user.display_name || user.email }}</summary>
        <div class="account-menu">
          <RouterLink v-if="user.role === 'admin'" to="/admin" @click="closeMenu">Администрирование</RouterLink>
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
.count { background:var(--accent); color:var(--canvas); border-radius:14px; padding:2px 6px; }
.admin-links { display:flex; gap:24px; color:var(--muted); }
.admin-links a { color:inherit; white-space:nowrap; padding: 28px 0; }
.admin-links a.router-link-exact-active { color:var(--accent-soft); box-shadow:inset 0 -3px var(--accent); }
.top-inner:has(.admin-links) { gap:28px; }
.top-inner:has(.admin-links) .brand { margin-right:48px; }
@media(max-width:990px){.top-inner:has(.admin-links){flex-wrap:wrap;gap:12px}.admin-links{order:5;width:100%;flex-wrap:wrap;gap:4px 16px}.admin-links a{padding:10px 0}}

.account { max-width:min(28vw, 350px); position: relative; margin-left: auto; min-width: 0; }
.account summary { cursor: pointer; color: var(--text); overflow: hidden; white-space: nowrap; text-overflow: ellipsis; padding: 12px 0; }
.account summary::after { content: ' ▾'; color: var(--muted); }
.account-menu { position: absolute; z-index: 3; right: 0; top: 100%; display: grid; min-width: 205px; padding: 5px; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; }
.account-menu > * { background: transparent; color: var(--text); text-align: left; padding: 10px 12px; font: inherit; }
.account-menu > *:hover { color: var(--accent); }
@media(max-width:600px){
  .top-inner:has(.admin-links) .brand { margin-right:0; }
  .admin-links { font-size:12px; }
  .account { max-width:32vw; }
  .top-inner:has(.admin-links) { padding-top:10px; }
}
</style>
