import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'

import { Protected } from '@/components/RouteGuards'
import { AuthProvider } from '@/context/AuthContext'
import { LoginPage } from '@/features/auth/LoginPage'
import { tokenStore } from '@/lib/api'

const amina = { id: 'u1', full_name: 'Amina', role: 'customer' }

const reply = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const server = vi.fn<typeof fetch>()

beforeEach(() => {
  server.mockReset()
  vi.stubGlobal('fetch', server)
})

function open(path: string) {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/dashboard" element={<p>Dashboard</p>} />
            <Route path="/wallet" element={<Protected>Your wallet</Protected>} />
            <Route path="/admin" element={<Protected roles={['admin']}>Admin tools</Protected>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

it('sends a signed-out visitor to log in, then back to the page they wanted', async () => {
  server.mockImplementation(async (url) =>
    String(url).endsWith('/auth/login')
      ? reply(200, { user: amina, access_token: 'a', refresh_token: 'r' })
      : reply(401, { message: 'Not signed in' }),
  )
  open('/wallet')

  await userEvent.type(await screen.findByLabelText(/email or phone/i), '0712345678')
  await userEvent.type(screen.getByLabelText(/password/i), 'a-long-password')
  await userEvent.click(screen.getByRole('button', { name: /log in/i }))

  expect(await screen.findByText('Your wallet')).toBeInTheDocument()
})

it('keeps a customer out of the admin pages', async () => {
  server.mockResolvedValue(reply(200, { user: amina }))
  open('/admin')

  expect(await screen.findByText('Dashboard')).toBeInTheDocument()
  expect(screen.queryByText('Admin tools')).not.toBeInTheDocument()
})

it('stays signed in for next time when the server cannot be reached', async () => {
  tokenStore.set('a', 'r')
  server.mockRejectedValue(new TypeError('Failed to fetch'))
  open('/wallet')

  await screen.findByLabelText(/email or phone/i)
  expect(tokenStore.refresh).toBe('r')
})

it('stays signed in when only the refresh cannot be reached', async () => {
  tokenStore.set('old', 'r')
  server.mockImplementation(async (url) => {
    if (String(url).endsWith('/auth/refresh')) throw new TypeError('Failed to fetch')
    return reply(401, { message: 'Expired' })
  })
  open('/wallet')

  await screen.findByLabelText(/email or phone/i)
  expect(tokenStore.refresh).toBe('r')
})

it('forgets the session when the server refuses it', async () => {
  tokenStore.set('old', 'r')
  server.mockImplementation(async () => reply(401, { message: 'Expired' }))
  open('/wallet')

  await screen.findByLabelText(/email or phone/i)
  expect(tokenStore.refresh).toBeNull()
})
