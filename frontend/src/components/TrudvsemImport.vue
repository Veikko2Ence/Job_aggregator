<script setup>
import { ref } from 'vue'
import { request } from '../api/session'

const emit = defineEmits(['imported'])
const query = ref('')
const busy = ref(false)
const message = ref('')
async function run() {
  busy.value = true
  message.value = ''
  try {
    const data = await request('/admin/imports/trudvsem', { query: query.value })
    message.value = `Добавлено: ${data.created}. Обновлено: ${data.updated}.`
    emit('imported')
  } catch (error) {
    message.value = error.message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <form class="panel" @submit.prevent="run">
    <strong>Работа России</strong>
    <label>Поиск <input v-model="query" placeholder="Например, Python" maxlength="200"></label>
    <button :disabled="busy">{{ busy ? 'Идёт импорт…' : 'Импортировать вакансии' }}</button>
    <p role="status">{{ message }}</p>
  </form>
</template>
