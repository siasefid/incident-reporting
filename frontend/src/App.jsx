import { useEffect, useRef, useState } from 'react'
import AppLayout from './components/AppLayout.jsx'
import { getIncidentTypes, submitReport } from './api/client.js'

const EMPTY_REPORT = {
  incident_type: '',
  noticed_at: '',
  affected_resource: '',
  description: '',
  actions_taken: '',
}
const STEPS = ['Start', 'Identify', 'Guidance', 'Report', 'Review', 'Confirmation']

function Progress({ stage }) {
  return (
    <nav className="progress" aria-label="Reporting steps">
      <ol>{STEPS.map((step, index) => <li key={step} aria-current={index === stage ? 'step' : undefined}>
        <span className="step-number">{index + 1}</span><span>{step}</span>
      </li>)}</ol>
    </nav>
  )
}

function Page({ title, children }) {
  return <section className="page-card" aria-labelledby="page-title"><h1 id="page-title" tabIndex="-1">{title}</h1>{children}</section>
}

function Start({ onStart }) {
  return <Page title="Not sure what happened? You can still report it.">
    <p>This guide will help you identify a type of information security concern and prepare a report. You do not need to know the technical cause or severity.</p>
    <div className="notice"><strong>Research prototype.</strong> Use fictional scenario information only. Do not enter real personal, organisational, or confidential information. Reports are stored on this computer and are not delivered to a real incident responder.</div>
    <button className="primary-button" onClick={onStart}>Start reporting</button>
  </Page>
}

function Category({ categories, selected, onSelect, error, loading, onRetry, onNext, onBack }) {
  return <Page title="What happened?"><p>Choose the option that best describes the concern. It is okay to be unsure.</p>
    {loading && <p role="status">Loading incident types…</p>}
    {error && <div role="alert" className="error-box"><p>{error}</p><button className="secondary-button" onClick={onRetry}>Try again</button></div>}
    {!loading && !error && <fieldset className="category-list"><legend>Incident type</legend>{categories.map((item) =>
      <label className="category-option" key={item.id}><input type="radio" name="incident_type" value={item.id} checked={selected === item.id} onChange={() => onSelect(item.id)} /><span><strong>{item.title}</strong><small>{item.description}</small></span></label>
    )}</fieldset>}
    <div className="actions"><button className="secondary-button" onClick={onBack}>Back</button><button className="primary-button" disabled={!selected || loading || Boolean(error)} onClick={onNext}>Continue</button></div>
  </Page>
}

function Guidance({ item, onBack, onNext }) {
  if (!item) return null
  return <Page title={item.title}>
    <p>{item.description}</p>
    <div className="guidance-grid">
      <section><h2>Things you may notice</h2><ul>{item.recognition_indicators.map((x) => <li key={x}>{x}</li>)}</ul></section>
      <section><h2>Examples</h2><ul>{item.practical_examples.map((x) => <li key={x}>{x}</li>)}</ul></section>
      <section><h2>What to do</h2><ul>{item.recommended_actions.map((x) => <li key={x}>{x}</li>)}</ul></section>
      <section><h2>What to avoid</h2><ul>{item.actions_to_avoid.map((x) => <li key={x}>{x}</li>)}</ul></section>
    </div>
    <div className="notice"><strong>Next step:</strong> {item.next_step_instructions}</div>
    <div className="actions"><button className="secondary-button" onClick={onBack}>Back</button><button className="primary-button" onClick={onNext}>Prepare a report</button></div>
  </Page>
}

function ReportForm({ report, onChange, onBack, onNext }) {
  const [attempted, setAttempted] = useState(false)
  const descriptionRef = useRef(null)
  const invalid = !report.description.trim()
  useEffect(() => {
    if (attempted && invalid) descriptionRef.current?.focus()
  }, [attempted, invalid])
  function continueToReview(event) {
    event.preventDefault()
    setAttempted(true)
    if (!invalid) onNext()
  }
  return <Page title="Tell us what you noticed">
    <p>Share what happened in your own words. Do not include passwords, sign-in codes, or real personal information.</p>
    <form onSubmit={continueToReview} noValidate>
      <label className="form-field">When did you notice it? <span className="optional">Optional</span><input type="datetime-local" value={report.noticed_at} onChange={(e) => onChange('noticed_at', e.target.value)} /></label>
      <label className="form-field">What work resource may be affected? <span className="optional">Optional</span><input maxLength="500" value={report.affected_resource} onChange={(e) => onChange('affected_resource', e.target.value)} placeholder="For example, your work email account" /></label>
      <label className="form-field">What happened? <span className="required">Required</span><textarea ref={descriptionRef} required maxLength="2000" rows="5" value={report.description} aria-invalid={attempted && invalid} aria-describedby={attempted && invalid ? 'description-error description-hint' : 'description-hint'} onChange={(e) => onChange('description', e.target.value)} /><small id="description-hint">Include what you observed and any relevant details. Do not include credentials. Maximum 2,000 characters.</small>{attempted && invalid && <span id="description-error" className="field-error">Describe what happened to continue.</span>}</label>
      <label className="form-field">Have you already taken any action? <span className="optional">Optional</span><textarea maxLength="1000" rows="3" value={report.actions_taken} onChange={(e) => onChange('actions_taken', e.target.value)} /><small>For example, anything you did after noticing it or anyone you contacted. Maximum 1,000 characters.</small></label>
      <div className="actions"><button type="button" className="secondary-button" onClick={onBack}>Back</button><button className="primary-button" type="submit">Review report</button></div>
    </form>
  </Page>
}

function Review({ report, category, onEdit, onSubmit, submitting, error }) {
  const date = report.noticed_at ? new Date(report.noticed_at).toLocaleString() : 'Not provided'
  return <Page title="Review your report">
    <p>Check the details before saving this report locally.</p>
    {error && <div role="alert" className="error-box">{error}</div>}
    <dl className="review-list"><dt>Incident type</dt><dd>{category?.title || report.incident_type}</dd><dt>When noticed</dt><dd>{date}</dd><dt>Affected resource</dt><dd>{report.affected_resource || 'Not provided'}</dd><dt>What happened</dt><dd className="preserve-lines">{report.description}</dd><dt>Actions taken</dt><dd className="preserve-lines">{report.actions_taken || 'Not provided'}</dd><dt>Report destination</dt><dd>{category?.destination.label || 'Configured support contact'}</dd></dl>
    <div className="notice">Your report will be saved in this local prototype. It will not be sent to {category?.destination.label || 'a real responder'}.</div>
    {submitting && <p className="save-status" role="status" aria-live="polite">Saving report locally. Please wait.</p>}
    <div className="actions"><button className="secondary-button" onClick={onEdit} disabled={submitting}>Edit report</button><button className="primary-button" onClick={onSubmit} disabled={submitting}>{submitting ? 'Saving…' : 'Save report'}</button></div>
  </Page>
}

function Confirmation({ receipt, onReset }) {
  return <Page title="Your report was saved">
    <p role="status">Report reference: <strong>{receipt.id}</strong></p>
    <p>Reporting channel: <strong>{receipt.destination.label}</strong></p>
    <div className="notice">{receipt.storage_notice}</div>
    <h2>What to do next</h2><p>{receipt.next_step_instructions}</p>
    <button className="primary-button" onClick={onReset}>Start another report</button>
  </Page>
}

function App() {
  const [stage, setStage] = useState(0)
  const [categories, setCategories] = useState([])
  const [categoryError, setCategoryError] = useState('')
  const [loadingCategories, setLoadingCategories] = useState(false)
  const [report, setReport] = useState(EMPTY_REPORT)
  const [receipt, setReceipt] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const submissionInProgress = useRef(false)
  const previousStage = useRef(stage)

  useEffect(() => {
    if (previousStage.current !== stage) {
      document.getElementById('page-title')?.focus()
      previousStage.current = stage
    }
  }, [stage])

  async function loadCategories() {
    setLoadingCategories(true)
    setCategoryError('')
    try { const result = await getIncidentTypes(); setCategories(result.incident_types) }
    catch { setCategoryError('Incident guidance could not be loaded. Check that the local application is running, then try again.') }
    finally { setLoadingCategories(false) }
  }
  const category = categories.find((item) => item.id === report.incident_type)
  function updateReport(key, value) { setReport((previous) => ({ ...previous, [key]: value })) }
  async function saveReport() {
    if (submissionInProgress.current) return
    submissionInProgress.current = true
    setSubmitting(true); setSubmitError('')
    const body = { ...report, noticed_at: report.noticed_at || null, affected_resource: report.affected_resource || null, actions_taken: report.actions_taken || null }
    try { setReceipt(await submitReport(body)); setStage(5) }
    catch (error) {
      setSubmitError(error.outcomeUnknown
        ? 'The app did not return confirmation. The report may have been saved; avoid an immediate retry to reduce the chance of a duplicate.'
        : error.message || 'The report could not be saved. It has not been submitted; please try again.')
    }
    finally { submissionInProgress.current = false; setSubmitting(false) }
  }
  function reset() { setStage(0); setReport({ ...EMPTY_REPORT }); setReceipt(null); setSubmitError('') }

  return <AppLayout><div className="flow-shell">{stage > 0 && stage < 5 && <Progress stage={stage} />}
    {stage === 0 && <Start onStart={() => { setStage(1); if (!categories.length) loadCategories() }} />}
    {stage === 1 && <Category categories={categories} selected={report.incident_type} onSelect={(id) => updateReport('incident_type', id)} loading={loadingCategories} error={categoryError} onRetry={loadCategories} onBack={() => setStage(0)} onNext={() => setStage(2)} />}
    {stage === 2 && <Guidance item={category} onBack={() => setStage(1)} onNext={() => setStage(3)} />}
    {stage === 3 && <ReportForm report={report} onChange={updateReport} onBack={() => setStage(2)} onNext={() => { setSubmitError(''); setStage(4) }} />}
    {stage === 4 && <Review report={report} category={category} onEdit={() => setStage(3)} onSubmit={saveReport} submitting={submitting} error={submitError} />}
    {stage === 5 && receipt && <Confirmation receipt={receipt} onReset={reset} />}
  </div></AppLayout>
}

export default App
