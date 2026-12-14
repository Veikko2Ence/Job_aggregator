import '@fontsource/montserrat/cyrillic-400.css'
import '@fontsource/montserrat/latin-400.css'
import '@fontsource/montserrat/cyrillic-600.css'
import '@fontsource/montserrat/latin-600.css'
import '@fontsource/oswald/cyrillic-300.css'
import '@fontsource/oswald/latin-300.css'
import '@fontsource/oswald/cyrillic-700.css'
import '@fontsource/oswald/latin-700.css'
import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './styles/main.css'

createApp(App).use(router).mount('#app')
