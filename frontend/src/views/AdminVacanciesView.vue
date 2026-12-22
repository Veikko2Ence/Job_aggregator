<script setup>
import { ref, watch } from 'vue'
import { request, user } from '../api/session'

const records = ref(null), log = ref([]), draft = ref(null), editId = ref(null)
const error = ref(''), busy = ref(false), journal = ref(false), status = ref(''), q = ref('')
const labels = { active:'Опубликована', hidden:'Скрыта', expired:'Неактивна' }
const actions = { create:'Добавление', update:'Изменение', hide:'Скрытие', show:'Публикация', delete:'Удаление' }
const keys = ['title', 'source_url', 'company', 'city', 'description', 'requirements']
let original
async function refresh(page=1) {
  const params = new URLSearchParams({page, q:q.value})
  if (status.value) params.set('status', status.value)
  records.value = await request('/admin/vacancies?' + params)
}
async function perform(fn) {
  if (busy.value) return
  error.value = ''
  busy.value = true
  try { await fn() }
  catch(e) { error.value = e.message }
  finally { busy.value = false }
}
watch(() => user.value?.id, () => {
  records.value = draft.value = null
  log.value = []
  journal.value = false
  if (user.value?.role === 'admin') perform(() => refresh())
}, {immediate:true})
function edit(row) {
  editId.value = row?.id
  original = Object.fromEntries(keys.map(k => [k, row?.[k] ?? '']))
  draft.value = {...original}
  error.value = ''
  window.scrollTo(0,0)
}
function save() {
  perform(async () => {
    const data = Object.fromEntries(Object.entries(draft.value).filter(([k,v]) => v !== original[k]))
    if (!editId.value) {
      await request('/admin/vacancies',draft.value)
      q.value = status.value = ''
    } else if (Object.keys(data).length) {
      await request('/admin/vacancies/'+editId.value,data,'PATCH')
    }
    draft.value = null
    await refresh()
  })
}
function change(row, remove=false) {
  if (remove && !window.confirm('Удалить вакансию «'+row.title+'»? Восстановить её через панель нельзя.')) return
  perform(async () => {
    const url = '/admin/vacancies/'+row.id
    if (remove) await request(url,undefined,'DELETE')
    else await request(url,{status:row.status==='hidden'?'active':'hidden'},'PATCH')
    const page = records.value.page
    await refresh(records.value.items.length===1 && page>1 ? page-1 : page)
  })
}
function showLog() {
  perform(async () => {
    if (!journal.value) log.value = await request('/admin/moderation-log')
    else await refresh()
    journal.value = !journal.value
  })
}
</script>

<template>
  <p v-if="user?.role !== 'admin'" class="panel">Раздел доступен администраторам. <RouterLink v-if="!user" to="/login">Войти</RouterLink></p>
  <section v-else>
    <header>
      <h1>{{ journal ? 'Журнал модерации' : draft ? (editId ? 'Изменить вакансию' : 'Новая вакансия') : 'Вакансии' }}</h1>
      <template v-if="!draft">
        <button class="reset" :disabled="busy" @click="showLog">{{ journal ? 'К вакансиям' : 'Журнал модерации' }}</button>
        <button v-if="!journal" :disabled="busy" @click="edit()">+ Добавить вакансию</button>
      </template>
    </header>
    <p v-if="error" role="alert">{{ error }} <button v-if="!draft" @click="perform(() => refresh())">Повторить</button></p>
    <div v-if="journal" class="panel">
      <p v-if="!log.length">В журнале пока нет записей.</p>
      <article v-for="item in log" :key="item.id">
        <strong>{{ actions[item.action] || item.action }}</strong>
        <span>Вакансия №{{ item.object_id }}</span>
        <span class="muted">{{ item.user_id ? 'Администратор №'+item.user_id : 'Учётная запись удалена' }}</span>
      </article>
    </div>
    <form v-else-if="draft" class="panel editor" @submit.prevent="save">
      <label>Должность *<input v-model.trim="draft.title" required maxlength="255"></label>
      <label>Ссылка на оригинал *<input v-model.trim="draft.source_url" type="url" pattern="https?://.+" required maxlength="1000" placeholder="https://example.org/jobs/1"></label>
      <label>Компания<input v-model.trim="draft.company" maxlength="255"></label>
      <label>Город (Россия)<input v-model.trim="draft.city" maxlength="120"></label>
      <label>Описание<textarea v-model="draft.description" maxlength="15000" rows="5"></textarea></label>
      <label>Требования<textarea v-model="draft.requirements" maxlength="15000" rows="5"></textarea></label>
      <footer>
        <button :disabled="busy">{{ editId ? 'Сохранить изменения' : 'Опубликовать' }}</button>
        <button type="button" class="reset" :disabled="busy" @click="draft=null; error=''">Отмена</button>
      </footer>
    </form>
    <template v-else>
      <form class="filters-row" @submit.prevent="perform(() => refresh())">
        <input v-model="q" aria-label="Поиск по названию" placeholder="Поиск по названию">
        <select v-model="status" aria-label="Статус" @change="perform(() => refresh())">
          <option value="">Все статусы</option>
          <option v-for="(label,key) in labels" :key="key" :value="key">{{ label }}</option>
        </select>
        <button :disabled="busy">Найти</button>
      </form>
      <div v-if="records" class="panel">
        <p v-if="!records.items.length">Ничего не найдено</p>
        <article v-for="row in records.items" :key="row.id">
          <div class="summary">
            <strong>{{ row.title }}</strong>
            <small class="muted">№{{ row.id }} · {{ row.source_name || 'Вручную' }} {{ row.company ? ' · '+row.company : '' }}</small>
          </div>
          <span class="badge" :class="{active:row.status==='active'}">{{ labels[row.status] || row.status }}</span>
          <footer>
            <button class="reset" :disabled="busy" @click="edit(row)">Изменить</button>
            <button v-if="row.status!=='expired'" class="reset" :disabled="busy" @click="change(row)">{{ row.status==='hidden'?'Показать':'Скрыть' }}</button>
            <button class="remove" :disabled="busy" @click="change(row,true)">Удалить</button>
          </footer>
        </article>
        <nav v-if="records.total>records.page_size" class="pagination">
          <button :disabled="busy || records.page===1" @click="perform(() => refresh(records.page-1))">Назад</button>
          {{ records.page }} / {{ Math.ceil(records.total/records.page_size) }}
          <button :disabled="busy || records.page*records.page_size>=records.total" @click="perform(() => refresh(records.page+1))">Далее</button>
        </nav>
      </div>
    </template>
  </section>
</template>

<style scoped>
header,article,footer,.filters-row { display:flex; gap:14px; align-items:center; flex-wrap:wrap; }
header,.filters-row { margin-bottom:26px; }
header h1 { margin:0 auto 0 0; }
article { padding:18px 0; justify-content:space-between; }
article + article { border-top:1px solid var(--border); }
.summary { display:grid; gap:6px; flex:1 1 270px; overflow-wrap:anywhere; }
.editor { display:grid; gap:18px; max-width:860px; }
label { display:grid; gap:6px; font-weight:600; }
textarea { resize:vertical; border-radius:8px; border:1px solid var(--border); background:var(--field); color:var(--text); font:inherit; padding:12px; }
.badge { padding:6px 10px; background:#392039; color:var(--accent-soft); border-radius:8px; }
.active { color:#89e7ca; background:#1e3733; }
.remove { background:transparent; color:#ffb6bc; }
</style>
