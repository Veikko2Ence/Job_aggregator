<script setup>
import { ref } from 'vue'
import { request, user } from '../api/session'
import bookmark from '../assets/bookmark.svg'

const props = defineProps({ vacancy: { type: Object, required: true }, showLabel: Boolean })
const emit = defineEmits(['change'])
const busy = ref(false)
const error = ref('')
async function toggle() {
  if (busy.value) return
  const adding = !props.vacancy.is_favorite
  busy.value = true
  error.value = ''
  try {
    if (adding) await request('/favorites', { vacancy_id: props.vacancy.id })
    else await request('/favorites/' + props.vacancy.id, undefined, 'DELETE')
    emit('change', adding)
  } catch (e) {
    if ((adding && e.status === 409) || (!adding && e.status === 404)) emit('change', adding)
    else error.value = e.message
  } finally { busy.value = false }
}
</script>
<template>
  <div v-if="user?.role === 'applicant'" class="favorite-control">
    <button class="favorite-button" :class="{saved:vacancy.is_favorite}" type="button" :disabled="busy"
      :aria-pressed="vacancy.is_favorite" :aria-label="(vacancy.is_favorite ? 'Убрать из избранного' : 'Добавить в избранное') + ' · ' + vacancy.title"
      :title="vacancy.is_favorite ? 'Убрать из избранного' : 'Добавить в избранное'" @click="toggle">
      <img :src="bookmark" alt=""><span v-if="showLabel">{{ vacancy.is_favorite ? 'В избранном' : 'В избранное' }}</span>
    </button>
    <small v-if="error" role="alert">{{error}}</small>
  </div>
</template>
<style scoped>
.favorite-button { display:inline-flex; align-items:center; justify-content:center; min-width:46px; min-height:46px; gap:8px; border:1px solid var(--border); background:var(--field); color:var(--text); }
.favorite-button img { opacity:.4; filter:grayscale(1); }
.favorite-button.saved img { opacity:1; filter:none; }
.favorite-button:hover,.favorite-button:focus-visible { border-color:var(--accent); }
.favorite-control small { display:block; }
</style>
