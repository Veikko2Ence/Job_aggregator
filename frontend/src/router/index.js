import { createRouter, createWebHistory } from 'vue-router'

import CatalogView from '../views/CatalogView.vue'
import RegisterView from '../views/RegisterView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/admin/vacancies', name: 'admin-vacancies', component: () => import('../views/AdminVacanciesView.vue'), meta: { title: 'Модерация вакансий' } },
    { path: '/notifications', name: 'notifications', component: () => import('../views/NotificationsView.vue'), meta: { title: 'Уведомления' } },
    { path: '/history', name: 'history', component: () => import('../views/HistoryView.vue'), meta: { title: 'История поиска' } },
    { path: '/admin', name: 'admin', component: () => import('../views/AdminView.vue'), meta: { title: 'Источники' } },
    { path: '/admin/runs', name: 'runs', component: () => import('../views/AdminView.vue'), meta: { title: 'Журнал сбора' } },
    { path: '/', name: 'catalog', component: CatalogView, meta: { title: 'Каталог вакансий' } },
    { path: '/vacancies/:id', name: 'vacancy', component: () => import('../views/VacancyView.vue'), meta: { title: 'Вакансия' } },
    { path: '/favorites', name: 'favorites', component: () => import('../views/FavoritesView.vue'), meta: { title: 'Избранное' } },
    { path: '/profile', name: 'profile', component: () => import('../views/ProfileView.vue'), meta: { title: 'Профиль' } },
    { path: '/login', name: 'login', component: RegisterView, meta: { title: 'Вход' } },
    { path: '/register', name: 'register', component: RegisterView, meta: { title: 'Регистрация' } },
  ],
})

router.afterEach((to) => {
  if (to.meta.title) document.title = `JobAgg — ${to.meta.title}`
})

export default router
