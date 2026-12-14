<script setup>
import { ref, watch } from 'vue'
import { user, request } from '../api/session'

const nickname = ref('')
const message = ref('')
const busy = ref(false)
watch(user, account => { nickname.value = account?.display_name || '' }, { immediate: true })
async function save() {
  busy.value = true
  try {
    user.value = await request('/profile', { display_name: nickname.value }, 'PATCH')
    message.value = 'Профиль сохранён.'
  } catch (error) {
    message.value = error.message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <h1>Профиль</h1>
  <form v-if="user" class="panel profile" @submit.prevent="save">
    <p>{{ user.email }}</p>
    <label>Ник <input v-model="nickname" maxlength="120" autocomplete="nickname"></label>
    <button :disabled="busy">Сохранить</button>
    <span role="status">{{ message }}</span>
  </form>
  <RouterLink v-else to="/login">Войти в аккаунт</RouterLink>
</template>
<style scoped>
.profile { max-width: 32rem; display: grid; gap: 1rem; }
.profile p { margin: 0; }
label { display: grid; gap: .4rem; }
input { background: var(--field); color: var(--text); padding: .8rem; border: 1px solid var(--border); border-radius: 8px; font: inherit; }
</style>
