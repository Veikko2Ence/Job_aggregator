<script setup>
import registrationMark from '../assets/jobagg-mark-registration.png'
import FormField from '../components/FormField.vue'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { profileQuery } from '../api/search'
import { request, user } from '../api/session'

const route = useRoute()
const router = useRouter()
const login = computed(() => route.name === 'login')
const email = ref('')
const password = ref('')
const confirmation = ref('')
const accepted = ref(false)
const busy = ref(false)
const error = ref('')

async function submit() {
  error.value = ''
  if (!login.value && (password.value.length < 8 || password.value !== confirmation.value)) {
    error.value = 'Введите одинаковый пароль от 8 символов в обоих полях.'
    return
  }
  busy.value = true
  try {
    const body = { email: email.value, password: password.value }
    if (!login.value) Object.assign(body, { password_confirmation: confirmation.value, accepted_terms: accepted.value })
    user.value = await request(login.value ? '/auth/login' : '/auth/register', body)
    let query = {}
    if (login.value && user.value.role === 'applicant') {
      // A temporary profile outage must not invalidate an otherwise successful login.
      const profile = await request('/profile').catch(() => null)
      if (profile) query = profileQuery(profile)
    }
    await router.push({path:'/', query})
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="registration">
    <aside class="register-intro" aria-labelledby="register-intro-title">
      <img class="register-mark" :src="registrationMark" alt="" width="82" height="82">
      <h2 id="register-intro-title">{{ login ? 'С возвращением' : 'Создайте аккаунт' }}</h2>
      <ul class="benefits" role="list">
        <li>Сохраняйте интересные вакансии в избранное</li>
        <li>Настраивайте фильтры по стеку и зарплате</li>
        <li>Отслеживайте новые предложения</li>
      </ul>
      <RouterLink class="back-link" to="/">← &nbsp;К каталогу</RouterLink>
    </aside>

    <section class="register-panel" aria-labelledby="register-title">
      <h1 id="register-title">{{ login ? 'Вход' : 'Создать аккаунт' }}</h1>
      <p class="form-intro">{{ login ? 'Введите почту и пароль.' : 'Укажите почту и придумайте пароль от 8 символов.' }}</p>

      <form class="register-form" @submit.prevent="submit">
        <div class="register-fields">
          <FormField v-model="email" autocomplete="email" label="Электронная почта" type="email" placeholder="ivanov@mail.ru" />
          <FormField
            v-model="password"
            label="Пароль"
            type="password"
            placeholder="Введите пароль"
            :autocomplete="login ? 'current-password' : 'new-password'"
          />
          <FormField
            v-if="!login" v-model="confirmation"
            label="Подтвердите пароль"
            type="password"
            placeholder="Повторите пароль"
            autocomplete="new-password"
          />
        </div>

        <label v-if="!login" class="terms"><input v-model="accepted" type="checkbox" required> Подтверждаю, что ознакомился и принимаю условия: <a href="https://hh.ru/account/agreement" target="_blank" rel="noopener">Соглашение об оказании услуг по содействию в трудоустройстве (оферта)</a>.</label>
        <button class="register-submit" type="submit" :disabled="busy" aria-describedby="register-status">
          {{ login ? 'Войти' : 'Зарегистрироваться' }}
        </button>
        <p id="register-status" class="register-status" role="status">{{ error }}</p>
      </form>

      <p class="register-footer">
        {{ login ? 'Впервые в JobAgg?' : 'Уже есть аккаунт?' }}
        <RouterLink class="login-link" :to="login ? '/register' : '/login'">{{ login ? 'Регистрация' : 'Войти' }}</RouterLink>
      </p>
    </section>
  </div>
</template>

<style scoped>
.terms { display: block; margin-top: 20px; }
.terms a { text-decoration: underline; }
.registration {
  display: grid;
  grid-template-columns: minmax(0, 581fr) minmax(0, 620fr);
  gap: 47px;
  font: 400 14px/1.35 'Montserrat', system-ui, sans-serif;
}

.register-intro,
.register-panel {
  min-height: 647px;
  border: 1px solid var(--border);
  border-radius: 20px;
}

.register-intro {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  padding: 129px 48px 58px;
  background: linear-gradient(90deg, var(--panel), #271c34 64%, #4c2546);
  color: var(--accent);
}

.register-mark {
  display: block;
  margin-left: 9px;
  border-radius: 10px;
  object-fit: cover;
}

.register-intro h2,
.register-panel h1 {
  margin: 0;
  font-family: 'Oswald', system-ui, sans-serif;
  font-weight: 700;
  line-height: 1.04;
}

.register-intro h2 { margin-top: 32px; font-size: clamp(44px, 5vw, 64px); }

.benefits {
  margin: 39px 0 23px;
  padding: 0;
  list-style: none;
  font: 300 20px/1.04 'Oswald', system-ui, sans-serif;
}

.back-link {
  margin-top: auto;
  margin-left: 13px;
  color: var(--accent-soft);
  font-weight: 600;
}

.register-panel {
  padding: 46px 57px 44px;
  background: var(--panel);
}

.register-panel h1 { font-size: 39px; }
.form-intro { margin: 17px 0 0; color: var(--muted); }
.register-form { margin-top: 37px; }
.register-fields { display: grid; gap: 21px; }

.register-submit {
  width: 100%;
  min-height: 46px;
  margin-top: 44px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  opacity: 0.85;
}

.register-status {
  margin: 7px 0 0;
  color: var(--muted);
  font-size: 12px;
}

.register-footer {
  display: flex;
  align-items: center;
  gap: 24px;
  margin: 11px 0 0;
  color: var(--muted);
  font-size: 13px;
}

.login-link {
  padding: 0;
  background: transparent;
  color: var(--accent-soft);
  font-weight: 600;
  opacity: 0.75;
}

@media (max-width: 1030px) {
  .registration { gap: 24px; }
  .register-intro, .register-panel { padding-right: 32px; padding-left: 32px; }
}

@media (max-width: 720px) {
  .registration { grid-template-columns: 1fr; }
  .register-panel { order: -1; }
  .register-intro, .register-panel { min-height: 0; padding: 32px 24px; }
  .register-form { margin-top: 26px; }
  .register-submit { margin-top: 26px; }
}
</style>
