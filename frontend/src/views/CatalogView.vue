<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { experience, getFilters, getVacancies } from '../api/vacancies'
import VacancyCard from '../components/VacancyCard.vue'
import { sortLabels, searchEntry } from '../api/search'
import { request, user } from '../api/session'

const route = useRoute(), router = useRouter()
const result = ref(null), options = ref({}), form = ref({})
const loading = ref(false), error = ref(''), validation = ref(''), filterError = ref(false)
const labels = { country:'Страна', region:'Регион', city:'Город', work_format:'Формат работы', employment_type:'Тип занятости', experience:'Опыт работы' }
let generation = 0
const historyError = ref(false)

async function load() {
  const current = ++generation
  loading.value = true
  error.value = ''
  try {
    const data = await getVacancies(route.query)
    if (current === generation) result.value = data
  } catch {
    if (current === generation) error.value = 'Не удалось получить результаты. Проверьте параметры поиска.'
  } finally {
    if (current === generation) loading.value = false
  }
}
async function loadOptions() {
  try { options.value = await getFilters(); filterError.value = false }
  catch { filterError.value = true }
}
function apply() {
  const { salary_min: min, salary_max: max } = form.value
  validation.value = ''
  if (String(min ?? '').trim() && String(max ?? '').trim() && Number(min) > Number(max)) {
    validation.value = 'Зарплата «от» должна быть меньше или равна зарплате «до».'
    return
  }
  const query = Object.fromEntries(Object.entries(form.value).filter(([k,v]) => k !== 'page' && String(v ?? '').trim()))
  router.push({path:'/',query})
  const entry = searchEntry(query)
  historyError.value = false
  if (user.value?.role === 'applicant' && (entry.q || Object.keys(entry.filters).length)) {
    request('/search-history',entry).catch(() => { historyError.value = true })
  }
}
function reset() {
  historyError.value = false
  form.value = {}
  validation.value = ''
  router.push('/')
}
watch(() => route.fullPath, () => {
  form.value = {...route.query}
  validation.value = ''
  load()
}, {immediate:true})
watch(() => user.value?.id, load)
onMounted(loadOptions)
</script>
<template>
  <div class="job-catalog">
    <form class="catalog-hero" @submit.prevent="apply">
      <h1>Каталог вакансий</h1>
      <div class="search-row"><input type="search" maxlength="500" aria-label="Поиск вакансий" placeholder="Должность, навык или компания" v-model="form.q"><button>Найти</button></div>
    </form>
    <div class="catalog-grid">
      <form class="filters panel" @submit.prevent="apply">
        <header><h2>Фильтры</h2><button type="button" class="reset" @click="reset">Сбросить</button></header>
        <template v-for="(label,key) in labels" :key="key">
          <fieldset v-if="key==='work_format'"><legend>Зарплата, ₽</legend><div class="money"><input v-model="form.salary_min" type="number" min="0" placeholder="От" aria-label="Зарплата от"><input v-model="form.salary_max" type="number" min="0" placeholder="До" aria-label="Зарплата до"></div></fieldset>
          <label>{{ label }}<select v-model="form[key]" :disabled="!options[key]?.length && !form[key]"><option :value="undefined">{{ options[key]?.length ? 'Все варианты' : 'Нет данных' }}</option><option v-if="form[key] && !options[key]?.includes(form[key])" :value="form[key]">{{ form[key] }}</option><option v-for="value in options[key]" :key="value" :value="value">{{ key==='experience' ? experience(value) : value }}</option></select></label>
        </template>
        <p v-if="validation" role="alert">{{ validation }}</p>
        <button v-if="filterError" type="button" @click="loadOptions">Повторить загрузку фильтров</button>
        <button>Применить фильтры</button>
      </form>
      <section>
        <p v-if="historyError" role="alert">Не удалось сохранить запрос в истории.</p>
        <div class="results-bar"><h2 v-if="!error">{{ loading ? 'Идёт поиск…' : 'Найдено вакансий: ' + (result?.total || 0) }}</h2>
          <select aria-label="На странице" :value="route.query.page_size || '20'" @change="router.push({query:{...route.query,page_size:$event.target.value,page:undefined}})">
            <option v-for="n of [2,5,10,20]" :key="n" :value="n">По {{ n }}</option>
          </select>
          <select aria-label="Сортировка" :value="route.query.sort || 'date'" @change="form.sort = $event.target.value; apply()">
            <option v-for="(label,key) in sortLabels" :key="key" :value="key">{{ label }}</option>
          </select>
        </div>
        <p v-if="error" class="panel" role="alert">{{ error }} <button @click="load">Повторить</button></p>
        <template v-else-if="!loading && result">
          <p v-if="!result.items.length" class="panel">Вакансии не найдены. <button class="reset" @click="reset">Сбросить поиск</button></p>
          <div class="vacancy-list"><VacancyCard v-for="job in result.items" :key="job.id" :vacancy="job" @favorite-change="job.is_favorite = $event" /></div>
          <nav v-if="result.total > result.page_size" class="pagination" aria-label="Страницы каталога">
            <button :disabled="result.page===1" @click="router.push({query:{...route.query,page:result.page-1}})">Назад</button>
            <span>{{result.page}} / {{Math.ceil(result.total/result.page_size)}}</span>
            <button :disabled="result.page*result.page_size>=result.total" @click="router.push({query:{...route.query,page:result.page+1}})">Далее →</button>
          </nav>
        </template>
      </section>
    </div>
  </div>
</template>

<style scoped>
.results-bar { flex-wrap:wrap; }
.results-bar h2 { margin-right:auto; }
.filters label, .filters select { min-width:0; max-width:100%; }
@media (max-width:640px) {
  .catalog-hero { padding:20px 14px; }
  .search-row button { width:auto; }
  .filters { min-width:0; }
  .results-bar h2 { width:100%; }
}
</style>
