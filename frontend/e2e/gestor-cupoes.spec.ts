import { expect, test } from '@playwright/test'

/**
 * Fluxo 2 E2E (Dinis): Proteção de rota para cliente e gestão de cupões pelo gestor.
 */
test('cliente sem papel gestor é bloqueado ao tentar aceder a /gestao/cupoes', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Utilizador').fill('ana')
  await page.getByLabel('Palavra-passe', { exact: true }).fill('pass1234')
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page).toHaveURL(/\/orders$/)

  await page.goto('/gestao/cupoes')
  await expect(page).toHaveURL(/\/products$/)
  await expect(page.getByRole('heading', { name: 'Cupões de desconto' })).not.toBeVisible()
})

test('gestor acede a /gestao/cupoes, vê os cupões do seed e altera estado na tabela', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Utilizador').fill('gestor')
  await page.getByLabel('Palavra-passe', { exact: true }).fill('pass1234')
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page).toHaveURL(/\/orders$/)

  await page.goto('/gestao/cupoes')
  await expect(page).toHaveURL(/\/gestao\/cupoes$/)
  await expect(page.getByRole('heading', { name: 'Cupões de desconto' })).toBeVisible()

  const firstRow = page.locator('table tbody tr').first()
  await expect(firstRow).toBeVisible()

  const toggleBtn = firstRow.getByRole('button', { name: /^(Desativar|Ativar)$/ })
  const initialLabel = (await toggleBtn.innerText()).trim()
  const nextLabel = initialLabel === 'Desativar' ? 'Ativar' : 'Desativar'

  await toggleBtn.click()
  await expect(firstRow.getByRole('button', { name: nextLabel })).toBeVisible()
})
