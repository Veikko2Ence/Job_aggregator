<script setup>
import FavoriteButton from '../components/FavoriteButton.vue'
import { user } from '../api/session'
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { salary, experience, dateLabel, getVacancy } from '../api/vacancies'
const route = useRoute()
const job = ref(null), error = ref('')
async function load() {
  error.value = ''
  try { job.value = await getVacancy(route.params.id) }
  catch(e) { error.value = e.message === 'HTTP 404' ? 'Вакансия недоступна.' : 'Не удалось загрузить вакансию.' }
}
watch(() => user.value?.id, load)
onMounted(load)
</script>
<template>
  <RouterLink class="source" :to="route.query.from === 'favorites' ? '/favorites' : {path:'/',query:route.query}">← {{ route.query.from === 'favorites' ? 'К избранному' : 'К результатам поиска' }}</RouterLink>
  <p v-if="error" role="alert">{{ error }} <button @click="load">Повторить</button></p>
  <p v-else-if="!job">Загрузка вакансии…</p>
  <template v-else>
    <header class="detail-hero panel"><h1>{{ job.title }}</h1><strong>{{ salary(job) }}</strong>
      <span class="tag" v-for="tag in [job.city || job.region,job.work_format,experience(job.experience),job.employment_type].filter(Boolean)" :key="tag">{{ tag }}</span>
    </header>
    <div class="detail-grid"><article class="panel detail-copy"><h2>О вакансии</h2><p>{{ job.company }}</p>
      <template v-if="job.description"><h3>Чем предстоит заниматься</h3><p>{{ job.description }}</p></template>
      <template v-if="job.requirements"><h3>Требования</h3><p>{{ job.requirements }}</p></template>
      <template v-if="job.schedule"><h3>График работы</h3><p>{{ job.schedule }}</p></template>
      <template v-if="job.skills.length"><h3>Ключевые навыки</h3><span v-for="skill in job.skills" :key="skill" class="tag">{{skill}}</span></template>
    </article>
    <aside><section class="panel"><h2>Оригинал вакансии</h2><p>{{ [job.source_name,dateLabel(job.published_at)].filter(Boolean).join(' · ') }}</p><a v-if="job.source_url" class="primary-link" :href="job.source_url" target="_blank" rel="noopener">Перейти к оригиналу ↗</a><div class="save-detail"><FavoriteButton :vacancy="job" show-label @change="job.is_favorite = $event" /><RouterLink v-if="!user" class="source" to="/login">Войти, чтобы сохранить вакансию</RouterLink></div></section>
    <section class="panel"><h2>Контакты работодателя</h2><template v-if="Array.isArray(job.contacts)"><p v-for="(c,i) in job.contacts" :key="i">{{c.contact_type}} · {{c.contact_value}}</p></template><template v-else-if="job.contacts"><p v-for="(value,key) in job.contacts" :key="key">{{key}} · {{value}}</p></template><p v-else>Контакты не указаны.</p></section></aside>
    </div>
  </template>
</template>

<style scoped>.save-detail { margin-top:16px; }.detail-grid > *, .detail-hero { min-width:0; overflow-wrap:anywhere; }
@media(max-width:640px){.detail-grid{grid-template-columns:minmax(0,1fr)}.detail-hero{padding:18px}}
</style>
