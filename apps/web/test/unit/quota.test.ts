import { afterAll, describe, expect, it } from 'vitest'
import { useDb } from '../../server/utils/db'
import {
  consumePageQuota,
  currentMonth,
  getPageQuota,
  refundPageQuota,
} from '../../server/utils/quota'
import { createTestUser, deleteTestUsers } from './fixtures'
import { testEnv } from './setup'

const LIMIT = testEnv.FREE_PAGES_PER_MONTH
const NOW = new Date('2026-11-18T12:00:00Z')

afterAll(deleteTestUsers)

describe('quota mensuel de pages', () => {
  it('calcule le mois en UTC', () => {
    expect(currentMonth(new Date('2026-11-30T23:30:00-02:00'))).toBe('2026-12')
  })

  it('refuse la page de trop', async () => {
    const userId = await createTestUser()
    for (let i = 0; i < LIMIT; i++) {
      expect(await consumePageQuota(useDb(), userId, NOW)).toBe(true)
    }
    expect(await consumePageQuota(useDb(), userId, NOW)).toBe(false)
    expect(await getPageQuota(useDb(), userId, NOW)).toMatchObject({ used: LIMIT, remaining: 0 })
  })

  it('ne dépasse jamais la limite, même avec des lancements simultanés', async () => {
    const userId = await createTestUser()
    const attempts = Array.from({ length: LIMIT + 5 }, () => consumePageQuota(useDb(), userId, NOW))
    const accepted = (await Promise.all(attempts)).filter(Boolean)
    expect(accepted).toHaveLength(LIMIT)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(LIMIT)
  })

  it('repart de zéro le mois suivant', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW)
    const nextMonth = new Date('2026-12-01T00:00:00Z')
    expect((await getPageQuota(useDb(), userId, nextMonth)).used).toBe(0)
  })

  it('rend une page sans jamais descendre sous zéro', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW)
    await refundPageQuota(useDb(), userId, currentMonth(NOW))
    await refundPageQuota(useDb(), userId, currentMonth(NOW))
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(0)
  })
})

describe('quota en mode composants (1 image = 1 page)', () => {
  it('consomme plusieurs pages d’un coup, ou aucune si le reste ne suffit pas', async () => {
    const userId = await createTestUser()
    expect(await consumePageQuota(useDb(), userId, NOW, 7)).toBe(true)
    expect(await consumePageQuota(useDb(), userId, NOW, 4)).toBe(false)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(7)
    expect(await consumePageQuota(useDb(), userId, NOW, 3)).toBe(true)
    expect((await getPageQuota(useDb(), userId, NOW)).remaining).toBe(0)
  })

  it('refuse une demande plus grande que le quota mensuel', async () => {
    const userId = await createTestUser()
    expect(await consumePageQuota(useDb(), userId, NOW, LIMIT + 1)).toBe(false)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(0)
  })

  it('rend plusieurs pages sans descendre sous zéro', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW, 3)
    await refundPageQuota(useDb(), userId, currentMonth(NOW), 5)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(0)
  })
})
