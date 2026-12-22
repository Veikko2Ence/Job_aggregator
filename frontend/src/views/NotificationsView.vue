<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { request, user } from '../api/session'

const router = useRouter()
const result = ref(null)
const error = ref('')
const busy = ref(false)
let turn = 0

async function load(page = 1) {
  const id = ++turn
  result.value = null
  error.value = ''
  if (user.value?.role !== 'applicant') return
  try {
    const data = await request('/notifications?page=' + page)
    if (turn === id) result.value = data
  } catch (e) {
    if (turn === id) error.value = e.message
  }
}
watch(() => user.value?.id, () => load(), {immediate:true})

async function read(item, open) {
  if (busy.value) return
  busy.value = true
  const id = turn
  error.value = ''
  try {
    if (!item.read_at) {
      const row = await request('/notifications/' + item.id + '/read', {}, 'PATCH')
      if (id !== turn) return
      Object.assign(item, row)
      window.dispatchEvent(new Event('jobagg:notifications-changed'))
    }
    if (open && item.vacancy_id) router.push({name:'vacancy', params:{id:item.vacancy_id}})
  } catch (e) {
    if (id === turn) error.value = e.message
  } finally { busy.value = false }
}
</script>

<template>
  <h1>Уведомления</h1>
  <p v-if="!user" class="panel"><RouterLink to="/login">Войдите</RouterLink>, чтобы открыть подборки.</p>
  <p v-else-if="user.role !== 'applicant'" class="panel">Подборки доступны соискателям.</p>
  <template v-else>
    <p v-if="error" role="alert">{{ error }} <button @click="load()">Повторить</button></p>
    <template v-if="result">
      <section v-if="!result.items.length" class="panel">
        <h2>Пока нет уведомлений</h2>
        <p>Заполните профиль и включите подборки. Подходящие новые вакансии появятся здесь не чаще раза в сутки.</p>
        <RouterLink class="source" to="/profile">Открыть профиль →</RouterLink>
      </section>
      <article v-for="item in result.items" :key="item.id" class="panel notice" :class="{unread:!item.read_at}">
        <div>
          <h2>{{ item.message }}</h2>
          <span class="muted">{{ new Date(item.delivered_at).toLocaleString('ru-RU') }}</span>
          <button v-if="!item.read_at" class="reset" :disabled="busy" @click="read(item,false)">Отметить прочитанным</button>
          <small v-else class="muted"> · Прочитано</small>
        </div>
        <button v-if="item.vacancy_id" class="open" :disabled="busy" @click="read(item,true)">Открыть вакансию</button>
        <span v-else class="closed">Объявление закрыто</span>
      </article>
      <nav v-if="result.total > result.page_size" class="pagination">
        <button :disabled="result.page===1" @click="load(result.page-1)">Назад</button>
        {{ result.page }} / {{ Math.ceil(result.total/result.page_size) }}
        <button :disabled="result.page*result.page_size>=result.total" @click="load(result.page+1)">Далее</button>
      </nav>
    </template>
    <p v-else-if="!error">Загрузка…</p>
  </template>
</template>

<style scoped>
.notice { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; margin:16px 0; gap:12px; }
.notice h2 { font-size:18px; overflow-wrap:anywhere; }
.unread { box-shadow:inset 4px 0 var(--accent); }
.open { background:var(--field); color:var(--text); border:1px solid var(--border); padding:12px 30px; }
.open:hover { color:var(--accent-soft); }
.closed { background:#432931; color:#ffb6bc; padding:6px 20px; border-radius:8px; }
</style>
