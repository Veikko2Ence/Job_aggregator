<script setup>
import { ref, watch } from 'vue'
import { request, user } from '../api/session'
import VacancyCard from '../components/VacancyCard.vue'

const items = ref([])
const loading = ref(false)
const error = ref('')
let generation = 0
async function load() {
  const turn = ++generation
  error.value = ''
  items.value = []
  if (user.value?.role !== 'applicant') return
  loading.value = true
  try {
    const data = await request('/favorites')
    if (turn === generation) items.value = data.items.map(job => ({
      ...job, requirements:job.brief_requirements, salary_min:job.salary?.min,
      salary_max:job.salary?.max, salary_currency:job.salary?.currency,
    }))
  } catch (e) {
    if (turn === generation) error.value = e.message
  } finally { if (turn === generation) loading.value = false }
}
watch(() => user.value?.id, load, {immediate:true})
</script>
<template>
  <h1>Избранное</h1>
  <p v-if="!user" class="panel"><RouterLink to="/login">Войдите</RouterLink>, чтобы открыть сохранённые вакансии.</p>
  <p v-else-if="user.role !== 'applicant'" class="panel">Избранное доступно соискателям.</p>
  <p v-else-if="loading" role="status">Загрузка…</p>
  <p v-else-if="error" class="panel" role="alert">{{ error }} <button @click="load">Повторить</button></p>
  <div v-else-if="items.length" class="vacancy-list">
    <VacancyCard v-for="job in items" :key="job.id" :vacancy="job" @favorite-change="items = items.filter(item => item.id !== job.id)" />
  </div>
  <div v-else class="panel"><h2>Пока нет сохранённых вакансий</h2><p>Нажмите на закладку в каталоге, чтобы добавить вакансию.</p><RouterLink class="source" to="/">Перейти в каталог →</RouterLink></div>
</template>
