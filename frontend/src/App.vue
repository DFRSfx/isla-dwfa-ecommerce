<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'

const auth = useAuth()
const router = useRouter()

onMounted(async () => {
  await auth.init()
})

async function handleLogout() {
  await auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="app-layout">
    <header class="navbar">
      <div class="nav-container">
        <h1 class="logo">
          <RouterLink :to="{ name: 'products' }">ISLA E-Commerce</RouterLink>
        </h1>
        <nav class="nav-links">
          <RouterLink :to="{ name: 'products' }">Loja</RouterLink>
          <a href="/runway.html" target="_blank" rel="noopener" class="nav-extra">Runway 3D ↗</a>
          <a href="/clothing-rail.html" target="_blank" rel="noopener" class="nav-extra">Calha 3D ↗</a>
          <template v-if="auth.isLoggedIn">
            <RouterLink :to="{ name: 'orders' }">As Minhas Encomendas</RouterLink>
            <span class="user-greeting">Olá, {{ auth.user?.username }}</span>
            <button class="btn-logout" @click="handleLogout">Sair</button>
          </template>
          <template v-else>
            <RouterLink :to="{ name: 'orders' }">Encomendas</RouterLink>
            <RouterLink :to="{ name: 'login' }">Entrar</RouterLink>
          </template>
        </nav>
      </div>
    </header>

    <main class="main-content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.navbar {
  background: white;
  border-bottom: 1px solid #e2e8f0;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
}
.nav-container {
  max-width: 1100px;
  margin: 0 auto;
  padding: 1rem 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.logo a {
  font-size: 1.25rem;
  font-weight: 700;
  color: #1e293b;
  text-decoration: none;
}
.nav-links {
  display: flex;
  align-items: center;
  gap: 1.25rem;
}
.nav-links a {
  color: #475569;
  text-decoration: none;
  font-weight: 500;
}
.nav-links a.router-link-active {
  color: #2563eb;
  font-weight: 600;
}
.nav-extra {
  font-size: 0.85rem;
  padding: 0.25rem 0.6rem;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  color: #334155;
  transition: all 0.15s ease;
}
.nav-extra:hover {
  background: #e2e8f0;
  color: #0f172a;
}
.user-greeting {
  font-size: 0.9rem;
  color: #64748b;
}
.btn-logout {
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  padding: 0.4rem 0.8rem;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9rem;
}
.btn-logout:hover {
  background: #fee2e2;
  color: #991b1b;
  border-color: #fca5a5;
}
.main-content {
  flex: 1;
  background: #f8fafc;
}
</style>
