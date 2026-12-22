<script setup>
import { ref, watch } from 'vue'
import { user, request } from '../api/session'
import { sortLabels, filterLabels } from '../api/search'
import { experience } from '../api/vacancies'

const data = ref(null), page = ref(1), busy = ref(false), error = ref('')
let generation = 0
async function load(target = 1) {
  const turn = ++generation
  error.value = ''
  data.value = null
  if (user.value?.role !== 'applicant') return
  page.value = target
  busy.value = true
  try {
    const result = await request('/search-history?page=' + target)
    if (turn === generation) data.value = result
  } catch (e) {
    if (turn === generation) error.value = e.message
  } finally {
    if (turn === generation) busy.value = false
  }
}
watch(() => user.value?.id, () => load(), {immediate:true})
</script>
<template>
  <h1>История поиска</h1>
  <p v-if="!user" class="panel"><RouterLink to="/login">Войдите</RouterLink>, чтобы открыть историю поиска.</p>
  <p v-else-if="user.role !== 'applicant'" class="panel">История доступна соискателям.</p>
  <p v-else-if="busy" role="status">Загружаем историю…</p>
  <p v-else-if="error" role="alert">{{ error }} <button @click="load(page)">Повторить</button></p>
  <template v-else-if="data">
    <article v-for="item in data.items" :key="item.id" class="panel">
      <div>
        <small v-if="item.created_at" class="muted">{{ new Date(item.created_at).toLocaleString('ru-RU') }}</small>
        <h2>{{ item.q || 'Поиск по фильтрам' }}</h2>
        <span v-for="(v,k) in item.filters" :key="k" class="tag">{{ filterLabels[k] }}: {{ k==='experience' ? experience(v) : v }}</span>
        <span class="tag">{{ sortLabels[item.sort] }}</span>
      </div>
      <RouterLink class="primary-link" :to="{path:'/',query:{...item.filters,q:item.q || undefined,sort:item.sort}}">Повторить поиск</RouterLink>
    </article>
    <p v-if="!data.total" class="panel">Здесь появятся ваши запросы. <RouterLink to="/">Перейти в каталог →</RouterLink></p>
    <nav v-if="data.total > data.page_size" class="pagination">
      <button :disabled="page===1" @click="load(page-1)">Назад</button>
      {{ page }} / {{ Math.ceil(data.total/data.page_size) }}
      <button :disabled="page*data.page_size>=data.total" @click="load(page+1)">Далее →</button>
    </nav>
  </template>
</template>
<style scoped>
article { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:16px; margin-bottom:16px; overflow-wrap:anywhere; }
h2 { margin:5px 0; }
.primary-link { padding-inline:24px; }
</style>
