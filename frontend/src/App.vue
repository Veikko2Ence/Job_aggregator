<script setup>
import AppHeader from './components/AppHeader.vue'
</script>

<template>
  <AppHeader />
  <main class="shell" :class="{ 'catalog-shell': ['catalog','vacancy','favorites','profile','admin','runs','history','notifications','admin-vacancies'].includes($route.name), 'registration-shell': ['login', 'register'].includes($route.name) }">
    <RouterView :key="$route.path" />
  </main>
</template>
