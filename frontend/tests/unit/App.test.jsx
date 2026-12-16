import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../../src/App.jsx'

vi.mock('../../src/api/client.js', () => ({
  getIncidentTypes: vi.fn(),
  submitReport: vi.fn(),
}))
import { getIncidentTypes, submitReport } from '../../src/api/client.js'

const makeCategory = (id, title, destination) => ({
  id,
  title,
  description: `Description for ${title}.`,
  recognition_indicators: [`Indicator for ${title}.`],
  practical_examples: [`Example for ${title}.`],
  recommended_actions: [`Recommended action for ${title}.`],
  actions_to_avoid: [`Action to avoid for ${title}.`],
  next_step_instructions: `Next step for ${title}.`,
  destination,
})
const categories = [
  {
    id: 'suspicious_email_or_message',
    title: 'Suspicious email or message',
    description: 'A message seems unusual or unexpected.',
    recognition_indicators: ['It asks for an urgent action.'],
    practical_examples: ['An unexpected sign-in link.'],
    recommended_actions: ['Stop interacting with the message.'],
    actions_to_avoid: ['Do not click unfamiliar links or open suspicious attachments.'],
    next_step_instructions: 'Keep the message available and follow IT Support instructions.',
    destination: { key: 'it_support', label: 'IT Support' },
  },
  makeCategory('lost_or_stolen_device', 'Lost or stolen device', { key: 'it_support', label: 'IT Support' }),
  makeCategory('suspicious_account_activity', 'Suspicious account activity', { key: 'it_support', label: 'IT Support' }),
  makeCategory('accidental_information_disclosure', 'Accidental information disclosure', { key: 'information_security_contact', label: 'Information Security Contact' }),
  makeCategory('suspicious_computer_behaviour', 'Suspicious computer behaviour', { key: 'it_support', label: 'IT Support' }),
  makeCategory('other_or_unsure', 'Other or unsure', { key: 'information_security_contact', label: 'Information Security Contact' }),
]
const category = categories[0]
const receipt = {
  id: 'IR-TEST-1',
  submitted_at: '2026-01-01T10:00:00Z',
  incident_type: category.id,
  destination: { key: 'it_support', label: 'IT Support' },
  next_step_instructions: category.next_step_instructions,
  storage_notice: 'Stored locally in this research prototype; not delivered to a real incident responder.',
}

beforeEach(() => {
  vi.clearAllMocks()
  getIncidentTypes.mockResolvedValue({ incident_types: categories })
  submitReport.mockResolvedValue(receipt)
})

afterEach(() => cleanup())

describe('incident reporting flow', () => {
  it('guides a fictional suspicious message report and confirms only after save', async () => {
    const user = userEvent.setup()
    render(<App />)

    expect(screen.getByText(/use fictional scenario information only/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    expect(await screen.findByLabelText(/suspicious email or message/i)).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByText(/do not click unfamiliar links/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional message asked me to sign in.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    expect(screen.getByText(/saved in this local prototype/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Save report' }))

    expect(await screen.findByRole('heading', { name: 'Your report was saved' })).toBeInTheDocument()
    expect(screen.getByText('IR-TEST-1')).toBeInTheDocument()
    expect(screen.getByText(/not delivered to a real incident responder/i)).toBeInTheDocument()
    expect(submitReport).toHaveBeenCalledWith(expect.objectContaining({
      incident_type: category.id,
      description: 'A fictional message asked me to sign in.',
      noticed_at: null,
      affected_resource: null,
      actions_taken: null,
    }))
  })

  it('renders every category and updates the guidance when the selection changes', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))

    expect(await screen.findAllByRole('radio')).toHaveLength(6)
    for (const item of categories) {
      await user.click(screen.getByRole('radio', { name: new RegExp(item.title, 'i') }))
      await user.click(screen.getByRole('button', { name: 'Continue' }))
      expect(screen.getByRole('heading', { name: item.title })).toBeInTheDocument()
      expect(screen.getByText(item.practical_examples[0])).toBeInTheDocument()
      expect(screen.getByText(item.next_step_instructions)).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Back' }))
    }
  })

  it('updates category and destination while preserving report information', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Back' }))
    await user.click(screen.getByRole('radio', { name: /accidental information disclosure/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByText(/next step for accidental information disclosure/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional document went to the wrong recipient.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    expect(screen.getByText('Accidental information disclosure')).toBeInTheDocument()
    expect(screen.getByText('Information Security Contact')).toBeInTheDocument()
    expect(screen.getByText(/will not be sent to Information Security Contact/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Edit report' }))
    await user.click(screen.getByRole('button', { name: 'Back' }))
    await user.click(screen.getByRole('button', { name: 'Back' }))
    await user.click(screen.getByRole('radio', { name: /lost or stolen device/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    expect(screen.getByLabelText(/what happened/i)).toHaveValue('A fictional document went to the wrong recipient.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    expect(screen.getByText('Lost or stolen device')).toBeInTheDocument()
    expect(screen.getByText('IT Support')).toBeInTheDocument()
  })

  it('requires a description and keeps draft values when returning to edit', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    expect(screen.getByText('Describe what happened to continue.')).toBeInTheDocument()
    expect(submitReport).not.toHaveBeenCalled()
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional report detail.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    await user.click(screen.getByRole('button', { name: 'Edit report' }))
    expect(screen.getByLabelText(/what happened/i)).toHaveValue('A fictional report detail.')
  })

  it('does not show confirmation when local saving fails', async () => {
    submitReport.mockRejectedValue(new Error('The report could not be saved. It has not been submitted; please try again.'))
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional report detail.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    await user.click(screen.getByRole('button', { name: 'Save report' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/has not been submitted/i)
    expect(screen.queryByRole('heading', { name: 'Your report was saved' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Edit report' }))
    expect(screen.getByLabelText(/what happened/i)).toHaveValue('A fictional report detail.')
  })

  it('explains an uncertain network outcome without claiming the report was not saved', async () => {
    const networkError = new Error('network unavailable')
    networkError.outcomeUnknown = true
    submitReport.mockRejectedValue(networkError)
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional report detail.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    await user.click(screen.getByRole('button', { name: 'Save report' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/may have been saved/i)
    expect(screen.queryByRole('heading', { name: 'Your report was saved' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Edit report' }))
    expect(screen.getByLabelText(/what happened/i)).toHaveValue('A fictional report detail.')
  })

  it('moves keyboard focus to the new stage heading and required field error', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    expect(screen.getByRole('heading', { name: 'What happened?' })).toHaveFocus()
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByRole('heading', { name: 'Suspicious email or message' })).toHaveFocus()
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    expect(screen.getByLabelText(/what happened/i)).toHaveFocus()
    expect(screen.getByLabelText(/what happened/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('prevents a second submission while the first save is pending', async () => {
    let resolveSave
    submitReport.mockImplementation(() => new Promise((resolve) => { resolveSave = resolve }))
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /suspicious email or message/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional report detail.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    await user.click(screen.getByRole('button', { name: 'Save report' }))

    const pendingButton = screen.getByRole('button', { name: 'Saving…' })
    expect(pendingButton).toBeDisabled()
    expect(submitReport).toHaveBeenCalledTimes(1)
    resolveSave(receipt)
    expect(await screen.findByRole('heading', { name: 'Your report was saved' })).toBeInTheDocument()
  })

  it('clears the selection and report when starting another report', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))
    await user.click(await screen.findByRole('radio', { name: /other or unsure/i }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByRole('button', { name: 'Prepare a report' }))
    await user.type(screen.getByLabelText(/what happened/i), 'A fictional uncertain concern.')
    await user.click(screen.getByRole('button', { name: 'Review report' }))
    await user.click(screen.getByRole('button', { name: 'Save report' }))
    await user.click(await screen.findByRole('button', { name: 'Start another report' }))
    await user.click(screen.getByRole('button', { name: 'Start reporting' }))

    expect(await screen.findAllByRole('radio')).toHaveLength(6)
    expect(screen.getAllByRole('radio').every((radio) => !radio.checked)).toBe(true)
  })
})
