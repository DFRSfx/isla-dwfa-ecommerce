<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuth } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuth()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref<string | null>(null)

async function handleSubmit() {
  loading.value = true
  error.value = null
  try {
    await auth.login(username.value, password.value)
    const next = (route.query.next as string) || '/orders'
    router.push(next)
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401) {
        error.value = 'credenciais inválidas'
      } else if (e.status === 429) {
        error.value = 'demasiadas tentativas'
      } else {
        error.value = e.message
      }
    } else if (e instanceof Error) {
      error.value = e.message
    } else {
      error.value = 'Erro ao efetuar autenticação.'
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-view">
    <div class="card">
      <h2>Iniciar Sessão</h2>
      <form @submit.prevent="handleSubmit">
        <div class="field">
          <label for="username">Nome de utilizador:</label>
          <input
            id="username"
            v-model="username"
            type="text"
            required
            autocomplete="username"
          />
        </div>

        <div class="field">
          <label for="password">Palavra-passe:</label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
          />
        </div>

        <p v-if="error" class="error-msg">{{ error }}</p>

        <button type="submit" :disabled="loading" class="btn-submit">
          {{ loading ? 'A autenticar...' : 'Entrar' }}
        </button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.login-view {
  max-width: 400px;
  margin: 3rem auto;
  padding: 1rem;
}
.card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 2rem;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
}
h2 {
  margin-top: 0;
  margin-bottom: 1.5rem;
  text-align: center;
}
.field {
  margin-bottom: 1rem;
}
label {
  display: block;
  margin-bottom: 0.25rem;
  font-weight: 500;
  color: #334155;
}
input {
  width: 100%;
  padding: 0.6rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  box-sizing: border-box;
}
.error-msg {
  color: #ef4444;
  font-weight: 500;
  margin-bottom: 1rem;
  font-size: 0.9rem;
}
.btn-submit {
  width: 100%;
  padding: 0.75rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  font-weight: 600;
  cursor: pointer;
}
.btn-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
