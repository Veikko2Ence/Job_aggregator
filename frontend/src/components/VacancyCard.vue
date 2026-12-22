<script setup>
import { salary, experience, dateLabel } from '../api/vacancies'
import FavoriteButton from './FavoriteButton.vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
const emit = defineEmits(['favorite-change'])
const route = useRoute()
const detailQuery = computed(() => route.name === 'favorites' ? { from:'favorites' } : route.query)
defineProps({ vacancy: { type: Object, required: true } })
</script>
<template>
  <article class="job panel">
    <span class="initial" aria-hidden="true">{{ (vacancy.company || vacancy.title)[0] }}</span>
    <div class="job-body">
      <small>{{ vacancy.company }}</small>
      <h2><RouterLink :to="{ name:'vacancy', params:{id:vacancy.id}, query:detailQuery }">{{ vacancy.title }}</RouterLink></h2>
      <p class="muted">{{ [vacancy.country, vacancy.city || vacancy.region, vacancy.work_format, vacancy.employment_type, experience(vacancy.experience)].filter(Boolean).join(' · ') }}</p>
      <p class="snippet">{{ vacancy.requirements }}</p>
      <a v-if="vacancy.source_url" class="source" :href="vacancy.source_url" target="_blank" rel="noopener">{{ [vacancy.source_name,dateLabel(vacancy.published_at)].filter(Boolean).join(' · ') }} ↗</a>
    </div>
    <div class="job-side"><strong>{{ salary(vacancy) }}</strong><div class="job-actions"><FavoriteButton :vacancy="vacancy" @change="emit('favorite-change', $event)" /><RouterLink class="details-link" :to="{name:'vacancy',params:{id:vacancy.id},query:detailQuery}">Подробнее</RouterLink></div></div>
  </article>
</template>

<style scoped>
.job-actions { display:flex; align-items:center; gap:12px; }
@media(max-width:640px){.job-side { flex-wrap:wrap; gap:10px; align-items:start; } .job { padding:15px; } .job-actions { flex-wrap:wrap; }}
</style>
