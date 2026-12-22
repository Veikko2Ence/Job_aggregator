<script setup>
import { ref, watch, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { request, user } from '../api/session'

const journal = useRoute().name === 'runs'
const sources = ref([]), runs = ref([]), draft = ref(null), editing = ref(null)
const busy = ref(''), error = ref(''), message = ref(''), term = ref('')
const endpoint = 'https://opendata.trudvsem.ru/api/v1/vacancies?offset=0&limit=20'
const fields = {
  id:'ID вакансии *', title:'Название *', url:'Ссылка *', company:'Компания', country:'Страна',
  city:'Город', salary_min:'Зарплата от', salary_max:'Зарплата до', currency:'Валюта',
  description:'Описание', requirements:'Требования', work_format:'Формат работы', date:'Дата публикации',
  employer_ref:'ID объявления работодателя', active:'Активна (true/false)'
}
const statuses = { queued:'В очереди', running:'Выполняется', success:'Успешно', partial:'Частично', error:'Ошибка' }

async function refresh() {
  if (journal) runs.value = await request('/admin/collection-runs')
  else sources.value = await request('/admin/sources')
}
async function perform(label, fn) {
  if (busy.value) return
  busy.value = label
  error.value = message.value = ''
  try { await fn() }
  catch (e) { error.value = e.message || 'Ошибка соединения' }
  finally { busy.value = '' }
}
watch(() => user.value?.role, role => {
  if (role === 'admin') perform('Загрузка…',refresh)
  else { sources.value = []; runs.value = []; draft.value = null }
}, {immediate:true})

function configure(row) {
  message.value = error.value = ''
  editing.value = row?.id
  draft.value = row ? {
    name:row.name, endpoint:row.endpoint, template:row.template, path:row.path, fields:{...row.fields}
  } : {name:'', endpoint:'', template:'json', path:'', fields:{id:'id',title:'title',url:'url'}}
}
function template() {
  const existing = sources.value.find(s => s.template === 'trudvsem')
  configure(existing)
  if (!existing) Object.assign(draft.value,{template:'trudvsem',name:'Работа России',endpoint})
}
function recognize() {
  message.value = ''
  if (editing.value) return
  const address = draft.value.endpoint.trim()
  if (/^https:\/\/opendata\.trudvsem\.ru\/api\/v1\/vacancies/.test(address)) {
    template()
    draft.value.endpoint = address
  }
}
function check(row) {
  const {name,endpoint,template,path,fields} = row
  perform('Проверяем API…',async()=>{
    const result = await request('/admin/sources/check',{name,endpoint,template,path,fields})
    message.value = result.received
      ? 'Получено записей: '+result.received+'. Пример: '+result.title+'. В каталог ничего не записано.'
      : 'Подключение установлено. Список пуст.'
  })
}
function save() {
  perform('Сохраняем…',async()=>{
    const id = editing.value
    await request('/admin/sources'+(id ? '/'+id : ''),draft.value,id ? 'PUT' : 'POST')
    draft.value = null
    await refresh()
    message.value = 'Настройки сохранены. Нажмите «Импортировать», чтобы загрузить вакансии.'
  })
}
function toggle(row) {
  perform('Изменяем состояние…',async()=>{
    await request('/admin/sources/'+row.id,{active:!row.active},'PATCH')
    await refresh()
  })
}
function remove(row) {
  if (!confirm('Удалить источник «'+row.name+'»?')) return
  perform('Удаляем источник…',async()=>{
    await request('/admin/sources/'+row.id, undefined, 'DELETE')
    await refresh()
  })
}
let timer
function run(row) {
  perform('Загружаем вакансии…',async()=>{
    const accepted = await request('/admin/collection-runs',row ? {source_id:row.id} : {})
    message.value = 'Запуск №'+accepted.id+' в очереди. Результат появится в журнале сбора.'
    clearInterval(timer)
    timer = setInterval(async()=>{
      if (user.value?.role !== 'admin') return clearInterval(timer)
      try {
        const entries = await request('/admin/collection-runs')
        if (journal) runs.value = entries
        const result = entries.find(r=>r.id===accepted.id)
        if (!result) return clearInterval(timer)
        if (['queued','running'].includes(result.status)) return
        clearInterval(timer)
        if (result.status==='error') { message.value=''; error.value=result.message; return }
        message.value = 'Добавлено: '+result.created+'. Обновлено: '+result.updated+'. Пропущено: '+result.skipped+'.'
      } catch {
        clearInterval(timer)
        error.value = 'Не удалось обновить журнал.'
      }
    },4000)
    await refresh()
  })
}
onUnmounted(()=>clearInterval(timer))
function setTerm() {
  if (!URL.canParse(draft.value.endpoint)) {
    error.value = 'Сначала укажите корректный адрес API.'
    return
  }
  const url = new URL(draft.value.endpoint)
  if (term.value.trim()) url.searchParams.set('text',term.value)
  else url.searchParams.delete('text')
  draft.value.endpoint = url.toString()
}
watch(() => draft.value?.endpoint, address => {
  if (draft.value?.template === 'trudvsem' && URL.canParse(address)) {
    term.value = new URL(address).searchParams.get('text') || ''
  }
})
</script>

<template>
  <div v-if="user?.role !== 'admin'" class="panel">Раздел доступен администраторам. <RouterLink v-if="!user" to="/login">Войти</RouterLink></div>
  <section v-else class="admin">
    <header>
      <h1>{{ journal ? 'Журнал сбора' : draft ? (editing ? 'Настройка источника' : 'Новый источник') : 'Источники' }}</h1>
      <footer v-if="journal">
        <button class="link" @click="perform('Обновляем…',refresh)">Обновить</button>
        <button :disabled="!!busy" @click="run()">Запустить сбор</button>
      </footer>
      <button v-else-if="!draft" :disabled="!!busy" @click="configure()">+ Добавить источник</button>
    </header>
    <p v-if="busy || error || message" role="status" :class="{error}">{{ busy || error || message }}</p>
    <div v-if="journal" class="panel scroll">
      <table>
        <thead><tr><th>Начало</th><th>Источник</th><th>Результат</th><th>Добавлено</th><th>Обновлено</th><th>Пропущено</th></tr></thead>
        <tbody>
          <tr v-for="r in runs" :key="r.id">
            <td>{{ new Date(r.started_at).toLocaleString('ru-RU') }}</td><td>{{ r.name }}<small v-for="detail in r.results" :key="detail.source_id">{{ detail.name }} · {{ statuses[detail.status] }}</small></td>
            <td><span class="badge" :class="{ok:r.status==='success'}">{{ statuses[r.status] }}</span><small>{{ r.message }}</small></td>
            <td>{{ r.created }}</td><td>{{ r.updated }}</td><td>{{ r.skipped }}</td>
          </tr>
          <tr v-if="!runs.length && !busy"><td colspan="6">Запусков пока нет. Импортируйте вакансии на странице «Источники».</td></tr>
        </tbody>
      </table>
    </div>
    <form v-else-if="draft" class="panel editor" @submit.prevent="save" @input="message = ''; error = ''">
      <fieldset :disabled="!!busy">
        <button v-if="!editing" type="button" class="link" @click="template">Использовать шаблон «Работа России»</button>
        <label>Название площадки<input v-model.trim="draft.name" required maxlength="150" placeholder="Например, Работа России"></label>
        <label v-if="draft.template!=='trudvsem'">Тип сбора<select v-model="draft.template" :disabled="!!editing"><option value="json">API · JSON</option><option value="html">HTML · JobPosting (JSON-LD)</option></select></label>
        <label>Адрес API · GET<input v-model="draft.endpoint" required type="url" pattern="https://.+" maxlength="1000" :placeholder="endpoint" @input="recognize"></label>
        <small>Публичная ссылка HTTPS без токенов. Один запуск обрабатывает до 100 записей из ответа.</small>
        <template v-if="draft.template==='trudvsem'">
          <p>Поля «Работы России» настроены автоматически. Сохранение обновит существующий источник.</p>
          <label>Поиск в «Работе России»<input v-model="term" placeholder="Например, Python" maxlength="150" @input="setTerm"></label>
        </template>
        <template v-else-if="draft.template==='json'">
          <label>Путь к массиву вакансий<input v-model.trim="draft.path" maxlength="200" placeholder="Например, results.jobs"></label>
          <small>Для массива в корне оставьте путь пустым. Поля указывайте относительно одной записи, например company.name или locations.0.city. Звёздочкой отмечены обязательные поля.</small>
          <div class="mapping">
            <label v-for="(label,key) in fields" :key="key">{{ label }}<input v-model.trim="draft.fields[key]" maxlength="200" :required="['id','title','url'].includes(key)" :placeholder="key"></label>
          </div>
        </template>
        <footer>
          <button type="button" class="outline" @click="check(draft)">Проверить</button>
          <button>Сохранить</button>
          <button class="link" type="button" @click="draft=null; error=''; message=''">Отмена</button>
        </footer>
      </fieldset>
    </form>
    <template v-else>
      <div class="panel scroll">
        <table>
          <thead><tr><th>Площадка</th><th>Тип сбора</th><th>Состояние</th><th>Действия</th></tr></thead>
          <tbody><tr v-for="s in sources" :key="s.id">
            <td><b>{{ s.name }}</b><small>{{ s.endpoint }}</small></td>
            <td>{{ s.template==='html' ? 'HTML' : 'API · GET' }}</td>
            <td><button class="badge" :class="{ok:s.active}" :disabled="!!busy" @click="toggle(s)">{{ s.active ? 'Включён' : 'Отключён' }}</button></td>
            <td><footer>
              <button class="link" :disabled="!!busy" @click="configure(s)">Настроить</button>
              <button class="link" :disabled="!!busy" @click="check(s)">Проверить</button>
              <button class="link" :disabled="!!busy" @click="remove(s)">Удалить</button>
              <button :disabled="!!busy || !s.active" @click="run(s)">Импортировать</button>
            </footer></td>
          </tr></tbody>
        </table>
      </div>
      <small>Нажмите на состояние источника, чтобы включить или отключить его. Вакансии отключённых площадок скрываются из каталога.</small>
    </template>
  </section>
</template>

<style scoped>
header,footer { display:flex; align-items:center; gap:18px; flex-wrap:wrap; }
header { justify-content:space-between; margin:16px 0 42px; }
header h1 { margin:0; }
header button,.editor button:not(.link) { min-height:46px; padding-inline:28px; }
.scroll { padding:0; overflow:auto; }
table { width:100%; border-collapse:collapse; text-align:left; font-size:13px; }
td,th { padding:24px; }
td { border-top:1px solid var(--border); }
th,small { color:var(--muted); }
small { display:block; font-size:13px; overflow-wrap:anywhere; margin-top:10px; }
td small { max-width:365px; font-size:12px; }
.badge { display:inline-block; text-align:center; background:#392039; color:var(--accent-soft); min-width:118px; border-radius:9px; padding:8px; }
.ok { color:#89e7ca; background:#1e3733; }
.link { background:none; padding:6px 0; color:var(--accent-soft); }
.outline { background:transparent; color:var(--text); border:1px solid var(--border); }
.editor { max-width:920px; padding:30px; }
fieldset { min-width:0; margin:0; padding:0; border:none; }
label { display:grid; gap:7px; font-weight:600; margin-top:18px; }
.mapping { display:grid; grid-template-columns:repeat(auto-fit,minmax(205px,1fr)); gap:0 18px; }
.editor footer { margin-top:28px; }
[role=status] { padding:16px; background:var(--panel); border-left:3px solid #89e7ca; overflow-wrap:anywhere; }
[role=status].error { border-color:var(--accent); }
</style>
