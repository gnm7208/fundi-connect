import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'

import { ToastProvider } from '@/context/ToastContext'
import { api } from '@/lib/api'
import type { Booking, Escrow } from '@/lib/types'

import { EscrowPaymentModal } from './EscrowPaymentModal'

const booking = {
  id: 'b1',
  title: 'Fix the kitchen sink',
  agreed_amount_cents: 300_000,
  fundi_amount_cents: 270_000,
  platform_fee_cents: 30_000,
} as Booking

function open(phone = '0712345678') {
  const client = new QueryClient()
  render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <EscrowPaymentModal booking={booking} defaultPhone={phone} onClose={() => {}} />
      </ToastProvider>
    </QueryClientProvider>,
  )
  return client
}

const send = () => userEvent.click(screen.getByRole('button', { name: /send m-pesa prompt/i }))

it('does not ask for money from a number that is not Kenyan', async () => {
  const push = vi.spyOn(api.payments, 'initiateStkPush')
  open('12345')
  await send()

  expect(screen.getByText(/enter a valid kenyan number/i)).toBeInTheDocument()
  expect(push).not.toHaveBeenCalled()
})

it('says the money is secured only once the server does, and refreshes the booking page', async () => {
  vi.spyOn(api.payments, 'initiateStkPush').mockResolvedValue({
    checkout_request_id: 'c1',
  } as Awaited<ReturnType<typeof api.payments.initiateStkPush>>)
  const status = vi
    .spyOn(api.payments, 'status')
    .mockResolvedValue({ status: 'pending' } as Escrow)
  const client = open()
  client.setQueryData(['escrow', 'b1'], { status: 'pending' })
  await send()

  expect(await screen.findByText('Check your phone')).toBeInTheDocument()
  await waitFor(() => expect(status).toHaveBeenCalled(), { timeout: 4000 })
  expect(screen.queryByText('Money secured')).not.toBeInTheDocument()

  status.mockResolvedValue({ status: 'held_in_escrow' } as Escrow)
  expect(await screen.findByText('Money secured', {}, { timeout: 4000 })).toBeInTheDocument()
  expect(client.getQueryState(['escrow', 'b1'])?.isInvalidated).toBe(true)
}, 12_000)

it('lets people try again after a failed payment', async () => {
  vi.spyOn(api.payments, 'initiateStkPush').mockResolvedValue({
    checkout_request_id: 'c1',
  } as Awaited<ReturnType<typeof api.payments.initiateStkPush>>)
  vi.spyOn(api.payments, 'status').mockResolvedValue({ status: 'failed' } as Escrow)
  open()
  await send()

  expect(
    await screen.findByText(/did not go through/i, {}, { timeout: 4000 }),
  ).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /send m-pesa prompt/i })).toBeEnabled()
}, 8_000)
