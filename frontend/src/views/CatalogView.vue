<script setup>
import { onMounted, ref } from 'vue'

import { getVacancies } from '../api/vacancies'
import VacancyCard from '../components/VacancyCard.vue'

const result = ref(null)
const loading = ref(false)
const error = ref(false)

async function load(page = 1) {
  loading.value = true
  error.value = false
  try {
    result.value = await getVacancies(page)
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
}

onMounted(() => load())
</script>

<template>
  <h1>Каталог вакансий</h1>
  <p v-if="loading" role="status" class="muted">Загрузка вакансий…</p>
  <div v-else-if="error" class="panel" role="alert">
    <p>Не удалось загрузить вакансии.</p>
    <button type="button" @click="load(result?.page ?? 1)">Повторить</button>
  </div>
  <template v-else-if="result">
    <p v-if="!result.items.length" class="panel muted">В каталоге пока нет вакансий.</p>
    <div v-else class="vacancy-list">
      <VacancyCard v-for="vacancy in result.items" :key="vacancy.id" :vacancy="vacancy" />
    </div>
    <nav v-if="result.total > result.page_size" class="pagination" aria-label="Страницы каталога">
      <button type="button" :disabled="result.page === 1" @click="load(result.page - 1)">Назад</button>
      <span>Страница {{ result.page }}</span>
      <button type="button" :disabled="result.page * result.page_size >= result.total" @click="load(result.page + 1)">Далее</button>
    </nav>
  </template>
</template>
