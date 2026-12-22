<script setup>
import { computed, ref, watch, nextTick } from 'vue'
import { profileQuery } from '../api/search'
import { request, user } from '../api/session'

const applicant = computed(() => user.value?.role === 'applicant')
const profile = ref(null)
const saved = ref(null)
const editing = ref(false)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const skill = ref('')
const adding = ref(false)
const skillInput = ref(null)
const nameInput = ref(null)
let generation = 0

async function load() {
  const turn = ++generation
  profile.value = saved.value = null
  editing.value = saving.value = adding.value = false
  error.value = notice.value = skill.value = ''
  loading.value = !!user.value
  if (!user.value) return
  try {
    const data = applicant.value
      ? await request('/profile')
      : { display_name: user.value.display_name || '', skills: [] }
    if (turn === generation) profile.value = saved.value = data
  } catch (e) {
    if (turn === generation) error.value = e.message
  } finally {
    if (turn === generation) loading.value = false
  }
}
watch(() => user.value?.id, load, { immediate: true })

async function edit() {
  profile.value = { ...saved.value, skills: [...saved.value.skills] }
  notice.value = error.value = ''
  editing.value = true
  await nextTick()
  nameInput.value?.focus()
}
function cancel() {
  profile.value = saved.value
  editing.value = adding.value = false
  error.value = skill.value = ''
}
async function startSkill() {
  adding.value = true
  await nextTick()
  skillInput.value?.focus()
}
function addSkill() {
  const name = skill.value.trim()
  const items = profile.value.skills
  if (name && !items.some(item => item.toLowerCase() === name.toLowerCase())) items.push(name)
  adding.value = false
  skill.value = ''
}
async function save() {
  if (saving.value || !editing.value) return
  addSkill()
  const turn = generation
  saving.value = true
  error.value = ''
  try {
    const data = applicant.value
      ? await request('/profile', profile.value, 'PUT')
      : await request('/profile', { display_name: profile.value.display_name }, 'PATCH')
    if (turn !== generation) return
    saved.value = profile.value = applicant.value ? data : { display_name: data.display_name || '', skills: [] }
    user.value.display_name = data.display_name
    editing.value = false
    notice.value = 'Изменения сохранены'
  } catch (e) {
    if (turn === generation) error.value = e.message
  } finally {
    if (turn === generation) saving.value = false
  }
}
</script>

<template>
  <div class="profile-page">
    <h1>Личный кабинет</h1>
    <p v-if="!user" class="panel"><RouterLink to="/login">Войдите</RouterLink>, чтобы открыть профиль.</p>
    <p v-else-if="loading" role="status">Загружаем профиль…</p>
    <p v-else-if="!profile" role="alert">{{ error }} <button @click="load">Повторить</button></p>
    <form v-else class="profile-layout" :class="{ admin: !applicant }" @submit.prevent="save">
      <section class="panel personal">
        <h2>{{ editing ? 'Редактирование профиля' : applicant ? 'Данные соискателя' : 'Данные администратора' }}</h2>
        <fieldset :disabled="saving" class="fields">
          <label>Имя (ник)<input ref="nameInput" v-model="profile.display_name" :readonly="!editing" maxlength="120" placeholder="Не указано"></label>
          <label class="muted">Электронная почта<input :value="user.email" readonly type="email"></label>
          <template v-if="applicant">
            <label class="wide">Желаемая должность<input v-model="profile.desired_position" :readonly="!editing" maxlength="255" :placeholder="editing ? 'Например, Python-разработчик' : 'Не указана'"></label>
            <label>Страна<input v-model="profile.country" :readonly="!editing" maxlength="120" :required="!!(profile.region.trim() || profile.city.trim())" pattern=".*\S.*" placeholder="Не указана"></label>
            <label>Город<input v-model="profile.city" :readonly="!editing" maxlength="120" placeholder="Не указан"></label>
            <label>Формат работы
              <select v-model="profile.preferred_work_format" :disabled="!editing">
                <option value="">Не указан</option><option>Удалённо</option><option>Офис</option><option>Гибрид</option>
              </select>
            </label>
            <label>Ключевые слова<input v-model="profile.keywords" :readonly="!editing" maxlength="500" :placeholder="editing ? 'Например, FastAPI, SQL' : 'Не указаны'"></label>
            <div class="wide">
              Навыки
              <div class="tags">
                <span v-if="!editing && !profile.skills.length" class="muted">Не указаны</span>
                <template v-for="(item, i) of profile.skills" :key="item">
                  <button v-if="editing" type="button" class="chip" :aria-label="'Удалить навык ' + item" @click="profile.skills.splice(i,1)">{{ item }} ×</button>
                  <span v-else class="chip">{{ item }}</span>
                </template>
                <template v-if="adding">
                  <input ref="skillInput" v-model="skill" maxlength="120" placeholder="Название навыка" aria-label="Новый навык" @keydown.enter.prevent="addSkill" @keydown.esc.prevent="skill = ''; adding = false">
                  <button type="button" class="add" @click="addSkill">Добавить</button>
                </template>
                <button v-else-if="editing && profile.skills.length < 30" type="button" class="add" @click="startSkill">+ Добавить навык</button>
              </div>
            </div>
          </template>
        </fieldset>
        <p v-if="error" role="alert">{{ error }}</p>
        <div class="actions">
          <template v-if="editing">
            <button type="submit" :disabled="saving">{{ saving ? 'Сохранение…' : 'Сохранить изменения' }}</button>
            <button class="secondary" type="button" :disabled="saving" @click="cancel">Отмена</button>
          </template>
          <button v-else type="button" @click="edit">Изменить данные</button>
          <span role="status" class="muted">{{ notice }}</span>
        </div>
      </section>
      <aside v-if="applicant">
        <section class="panel">
          <h2>О себе</h2>
          <label>Регион<input v-model="profile.region" :readonly="!editing || saving" maxlength="120" placeholder="Не указан"></label>
          <label>Краткое описание<textarea v-model="profile.description" :readonly="!editing || saving" maxlength="2000" rows="5" :placeholder="editing ? 'Расскажите о своём опыте и интересах' : 'Не заполнено'"></textarea></label>
        </section>
        <section class="panel">
          <h2>Уведомления по профилю</h2>
          <p class="muted">Новые подходящие вакансии появятся в разделе <RouterLink to="/notifications">«Уведомления»</RouterLink> не чаще раза в сутки.</p>
          <label class="switch">
            <input v-model="profile.notification_enabled" type="checkbox" role="switch" :disabled="!editing || saving" aria-label="Подборки вакансий">
            {{ profile.notification_enabled ? 'Подборки включены' : 'Подборки выключены' }}
          </label>
        </section>
        <section class="panel">
          <h2>Поиск по профилю</h2>
          <p class="muted">Открыть каталог с сохранёнными критериями.</p>
          <RouterLink class="primary-link" :to="{path:'/',query:profileQuery(saved)}">Найти по профилю</RouterLink>
        </section>
      </aside>
    </form>
  </div>
</template>

<style scoped>
.profile-page { padding-top: 24px; }
.profile-page h1 { font-size: 52px; margin-bottom: 43px; }
.profile-layout { display: grid; grid-template-columns: minmax(0,777fr) minmax(0,447fr); align-items: start; gap: 24px; }
.admin .personal { min-height: auto; }
.personal { padding: 21px 27px 39px; min-height: 645px; display: flex; flex-direction: column; }
h2 { font-size: 21px; line-height: 1.35; }
.fields { margin: 32px 0 42px; padding: 0; border: 0; min-width: 0; display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 22px 18px; font-size: 13px; font-weight: 600; }
.wide { grid-column: 1/-1; }
label { display: grid; gap: 5px; font-size: 13px; font-weight: 600; min-width: 0; }
.profile-page :is(input:not([type=checkbox]),select,textarea) { width: 100%; min-width: 0; height: 46px; font: 400 14px/1.35 Montserrat,sans-serif; padding: 12px 13px; border-radius: 9px; color: var(--text); border: 1px solid var(--border); background: var(--field); }
.profile-page :is(input[readonly],select:disabled,textarea[readonly]) { color: var(--muted); opacity: 1; }
.profile-page .fields select { appearance: none; background: var(--field) url('../assets/select-arrow.svg') no-repeat right 13px center; }
.profile-page textarea { resize: vertical; height: 132px; }
:focus-visible { outline: 2px solid var(--accent-soft); outline-offset: 2px; }
.tags,.actions,.switch { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.tags { margin-top: 9px; min-height: 30px; }
.tags .chip { background: #392039; color: var(--accent-soft); border-radius: 8px; padding: 5px 13px; overflow-wrap: anywhere; max-width: 100%; }
.tags .add { background: transparent; padding: 5px 0; color: var(--accent-soft); }
.profile-page .tags input { width: 180px; }
.actions { margin-top: auto; }
.actions button { min-width: 237px; min-height: 46px; }
.actions .secondary { min-width: 120px; background: transparent; border: 1px solid var(--border); color: var(--text); }
aside { display: grid; gap: 24px; }
aside .panel { padding: 24px; }
aside .primary-link { margin-top: 20px; }
aside h2 { font-size: 19px; }
aside label { margin-top: 17px; }
.switch { font-weight: 400; font-size: 14px; }
.profile-page .switch input { appearance: none; margin: 0; padding: 4px; background: var(--border); width: 49px; height: 25px; border: none; border-radius: 14px; }
.switch input::before { content: ''; display: block; border-radius: 50%; width: 17px; height: 17px; background: var(--text); }
.profile-page .switch input:checked { background: var(--accent); }
.switch input:checked::before { transform: translateX(24px); background: var(--canvas); }
.switch input:enabled { cursor: pointer; }
[role=alert] { color: var(--accent-soft); }
@media (max-width: 850px) {
  .profile-layout { grid-template-columns: 1fr; }
  .profile-page h1 { font-size: 40px; }
  .personal { min-height: auto; }
}
@media (max-width: 540px) {
  .fields { grid-template-columns: 1fr; }
  .actions button { min-width: 0; width: 100%; }
}
</style>
