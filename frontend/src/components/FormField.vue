<script setup>
import { ref, useId } from 'vue'

import eyeIcon from '../assets/eye.svg'

const props = defineProps({
  label: { type: String, required: true },
  type: { type: String, default: 'text' },
  placeholder: { type: String, default: '' },
  autocomplete: { type: String, default: 'off' },
})

const model = defineModel({ type: String })
const id = useId()
const visible = ref(false)
</script>

<template>
  <div class="form-field">
    <label :for="id">{{ label }}</label>
    <div class="form-field-control">
      <input
        v-model="model"
        required
        :id="id"
        :type="visible ? 'text' : props.type"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :class="{ 'has-reveal': type === 'password' }"
      >
      <button
        v-if="type === 'password'"
        type="button"
        class="reveal"
        :aria-label="visible ? 'Скрыть пароль' : 'Показать пароль'"
        :aria-controls="id"
        :aria-pressed="visible"
        @click="visible = !visible"
      >
        <img :src="eyeIcon" alt="" width="18" height="18">
      </button>
    </div>
  </div>
</template>

<style scoped>
.form-field {
  display: grid;
  gap: 7px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.35;
}

label { font-weight: 600; }
.form-field-control { position: relative; }

input {
  display: block;
  width: 100%;
  height: 46px;
  padding: 0 14px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--field);
  color: var(--text);
  font: inherit;
}

input::placeholder { color: var(--muted); opacity: 1; }
input.has-reveal { padding-right: 50px; }

.reveal {
  position: absolute;
  inset: 3px 4px 3px auto;
  display: grid;
  width: 40px;
  place-items: center;
  padding: 0;
  background: transparent;
}

.reveal:hover,
.reveal[aria-pressed='true'] { background: var(--panel); }

input:focus-visible,
.reveal:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
</style>
