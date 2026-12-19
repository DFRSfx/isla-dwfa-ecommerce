import { expect, test } from '@playwright/test'

/**
 * Fluxo 1 E2E (Dário): Cliente autentica-se, escolhe um produto do catálogo,
 * cria uma encomenda, paga-a e exporta o relatório assíncrono (POST 202 + Celery).
 */
test('cliente: login, encomenda, pagamento e relatório assíncrono', async ({ page }) => {
  // 1. Login com credenciais de demonstração do seed
  await page.goto('/login')
  await page.getByLabel('Utilizador').fill('ana')
  await page.getByLabel('Palavra-passe', { exact: true }).fill('pass1234')
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page).toHaveURL(/\/orders$/)
  await expect(page.getByRole('heading', { name: 'As minhas encomendas' })).toBeVisible()

  // 2. Ir ao catálogo, abrir o primeiro produto e adicionar ao saco
  await page.goto('/')
  const firstProductLink = page.locator('a[href^="/products/"]').first()
  await expect(firstProductLink).toBeVisible()
  await firstProductLink.click()
  await expect(page).toHaveURL(/\/products\/\d+/)

  const addToBagBtn = page.getByRole('button', { name: 'Adicionar ao saco' }).first()
  await expect(addToBagBtn).toBeEnabled()
  await addToBagBtn.click()

  // 3. Abrir o saco através do toast e finalizar encomenda
  await page.getByRole('button', { name: 'Ver saco' }).click()
  const checkoutBtn = page.getByRole('button', { name: /Finalizar encomenda/i })
  await expect(checkoutBtn).toBeVisible()
  await checkoutBtn.click()
  await expect(page).toHaveURL(/\/orders\/new$/)

  await page.getByLabel('Morada').fill('Rua da Alegria, 42')
  await page.getByLabel('Código postal').fill('4400-123')
  await page.getByLabel('Cidade').fill('Vila Nova de Gaia')
  await page.getByLabel('Telemóvel').fill('912345678')
  await page.getByRole('button', { name: /Confirmar encomenda/i }).click()

  // 4. Redirecionado para /orders: pagar a nova encomenda pendente
  await expect(page).toHaveURL(/\/orders$/)
  const payBtn = page.getByRole('button', { name: /^Pagar / }).first()
  await expect(payBtn).toBeVisible()
  await payBtn.click()
  await expect(page.getByText(/Recibo enviado em segundo plano/i)).toBeVisible()

  // 5. Exportar relatório assíncrono (POST 202 + worker Celery + polling)
  await page.getByRole('button', { name: 'Exportar relatório' }).click()
  const reportPanel = page.getByRole('region', { name: 'Relatório de encomendas' })
  await expect(reportPanel).toContainText('Relatório concluído', { timeout: 20_000 })
  await expect(reportPanel).toContainText('encomenda')
})
