import { createRouter, createWebHistory } from 'vue-router'

import CatalogView from '../views/CatalogView.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [{ path: '/', name: 'catalog', component: CatalogView }],
})
