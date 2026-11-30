<script setup>
defineProps({ vacancy: { type: Object, required: true } })
</script>

<template>
  <article class="panel">
    <h2>{{ vacancy.title }}</h2>
    <p v-if="vacancy.company || vacancy.city" class="muted">
      {{ [vacancy.company, vacancy.city].filter(Boolean).join(' · ') }}
    </p>
  </article>
</template>
