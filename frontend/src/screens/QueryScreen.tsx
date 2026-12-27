import { ShieldCheck, ShieldX } from 'lucide-react'
import { type FormEvent, type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'
import { fetchCatalog, postCountQuery } from '../api'
import { Badge, EmptyState, ErrorState, LoadingState } from '../components/States'
import { Panel } from '../components/ui/Panel'
import { formatNumber } from '../format'
import type { CatalogResponse, CountQueryRequest, CountQueryResponse, LabOp } from '../types'

const LAB_OPERATORS: LabOp[] = ['>', '>=', '<', '<=', '=']

export function QueryScreen() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null)
  const [loadingCatalog, setLoadingCatalog] = useState(true)
  const [catalogError, setCatalogError] = useState<string | null>(null)

  const [diagnosisCode, setDiagnosisCode] = useState('')
  const [drug, setDrug] = useState('')
  const [labCode, setLabCode] = useState('')
  const [labOp, setLabOp] = useState<LabOp>('>')
  const [labValue, setLabValue] = useState('')

  const [queryLoading, setQueryLoading] = useState(false)
  const [queryError, setQueryError] = useState<string | null>(null)
  const [result, setResult] = useState<CountQueryResponse | null>(null)
  const [appliedSummary, setAppliedSummary] = useState<string[]>([])

  const loadCatalog = useCallback(async () => {
    setLoadingCatalog(true)
    setCatalogError(null)
    try {
      const data = await fetchCatalog()
      setCatalog(data)
    } catch (err) {
      setCatalogError(err instanceof Error ? err.message : 'Failed to load catalog.')
    } finally {
      setLoadingCatalog(false)
    }
  }, [])

  useEffect(() => {
    void loadCatalog()
  }, [loadCatalog])

  const selectedLab = useMemo(
    () => catalog?.labs.find((item) => item.code === labCode) ?? null,
    [catalog, labCode],
  )

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setQueryError(null)

    const payload: CountQueryRequest = {}
    const summary: string[] = []

    if (diagnosisCode) {
      payload.diagnosis_code = diagnosisCode
      const diag = catalog?.diagnoses.find((d) => d.code === diagnosisCode)
      summary.push(`Diagnosis: ${diag ? `${diag.description} (${diag.code})` : diagnosisCode}`)
    }

    if (drug) {
      payload.drug = drug
      summary.push(`Drug: ${drug}`)
    }

    if (labCode) {
      if (labValue.trim() === '') {
        setQueryError('Enter a numeric threshold value for the selected lab test.')
        return
      }
      const parsed = Number(labValue)
      if (!Number.isFinite(parsed)) {
        setQueryError('Lab threshold must be a valid finite number.')
        return
      }
      payload.lab = { code: labCode, op: labOp, value: parsed }
      const unitLabel = selectedLab?.unit ? ` ${selectedLab.unit}` : ''
      summary.push(`Lab: ${selectedLab?.description ?? labCode} ${labOp} ${parsed}${unitLabel}`)
    }

    setQueryLoading(true)
    try {
      const resp = await postCountQuery(payload)
      setResult(resp)
      setAppliedSummary(summary.length > 0 ? summary : ['All patients (no filters)'])
    } catch (err) {
      setResult(null)
      setQueryError(err instanceof Error ? err.message : 'Query failed.')
    } finally {
      setQueryLoading(false)
    }
  }

  const handleExample = () => {
    if (!catalog) return
    const hasDiabetes = catalog.diagnoses.some((d) => d.code === '44054006')
    const hasMetformin = catalog.drugs.some((d) => d.name === 'metformin')
    const hasHba1c = catalog.labs.some((l) => l.code === '4548-4')

    setDiagnosisCode(hasDiabetes ? '44054006' : '')
    setDrug(hasMetformin ? 'metformin' : '')
    if (hasHba1c) {
      setLabCode('4548-4')
      setLabOp('>')
      setLabValue('5.7')
    } else {
      setLabCode('')
      setLabOp('>')
      setLabValue('')
    }
    setResult(null)
    setQueryError(null)
    setAppliedSummary([])
  }

  const handleClear = () => {
    setDiagnosisCode('')
    setDrug('')
    setLabCode('')
    setLabOp('>')
    setLabValue('')
    setResult(null)
    setQueryError(null)
    setAppliedSummary([])
  }

  if (loadingCatalog) return <LoadingState label="Loading query catalog..." />
  if (catalogError) {
    return <ErrorState title="Could not load catalog" message={catalogError} onRetry={loadCatalog} />
  }
  if (
    !catalog ||
    (catalog.diagnoses.length === 0 && catalog.drugs.length === 0 && catalog.labs.length === 0)
  ) {
    return (
      <EmptyState
        title="Catalog is empty"
        description="Only diagnoses, drugs, and numeric labs with at least 10 patients appear here. Run the pipeline with a larger cohort to enable queries."
      />
    )
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-12">
      <Panel
        title="Count query"
        description="Filters are combined with AND. The lists show only items with at least 10 distinct patients."
        className="lg:col-span-7"
      >
        <form onSubmit={handleSubmit} className="grid gap-5">
          <Field label="Diagnosis (SNOMED)">
            <select
              value={diagnosisCode}
              onChange={(e) => setDiagnosisCode(e.target.value)}
              className="cb-input"
            >
              <option value="">Any diagnosis</option>
              {catalog.diagnoses.map((d) => (
                <option key={d.code} value={d.code}>
                  {d.description} ({d.code}), {formatNumber(d.patient_count)} patients
                </option>
              ))}
            </select>
          </Field>

          <Field label="Medication ingredient">
            <select value={drug} onChange={(e) => setDrug(e.target.value)} className="cb-input">
              <option value="">Any medication</option>
              {catalog.drugs.map((d) => (
                <option key={d.name} value={d.name}>
                  {d.name}, {formatNumber(d.patient_count)} patients
                </option>
              ))}
            </select>
          </Field>

          <div className="cb-well grid grid-cols-3 gap-3 rounded-[18px] p-4">
            <Field label="Numeric lab (LOINC)" className="col-span-3">
              <select
                value={labCode}
                onChange={(e) => {
                  const next = e.target.value
                  setLabCode(next)
                  if (!next) {
                    setLabOp('>')
                    setLabValue('')
                  }
                }}
                className="cb-input"
              >
                <option value="">No lab filter</option>
                {catalog.labs.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.description} ({l.code}){l.unit ? ` [${l.unit}]` : ''}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Operator">
              <select
                value={labOp}
                onChange={(e) => setLabOp(e.target.value as LabOp)}
                disabled={!labCode}
                className="cb-input"
              >
                {LAB_OPERATORS.map((op) => (
                  <option key={op} value={op}>
                    {op}
                  </option>
                ))}
              </select>
            </Field>
            <Field label={selectedLab?.unit ? `Value (${selectedLab.unit})` : 'Value'} className="col-span-2">
              <input
                type="number"
                step="any"
                value={labValue}
                onChange={(e) => setLabValue(e.target.value)}
                disabled={!labCode}
                placeholder={labCode ? 'e.g. 5.7' : 'Select a lab first'}
                className="cb-input"
              />
            </Field>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button type="submit" disabled={queryLoading} className="cb-btn cb-btn-ink">
              {queryLoading ? 'Running...' : 'Run count query'}
            </button>
            <button type="button" onClick={handleExample} className="cb-btn">
              Example
            </button>
            <button type="button" onClick={handleClear} className="cb-btn cb-btn-ghost">
              Clear
            </button>
          </div>
        </form>
      </Panel>

      {/* No entrance animation here: a result is readable as soon as it arrives. */}
      <section aria-label="Result" aria-live="polite" className="lg:col-span-5">
        {queryLoading && <LoadingState label="Running the query..." />}

        {!queryLoading && queryError && <ErrorState title="Query error" message={queryError} />}

        {!queryLoading && !queryError && !result && (
          <EmptyState
            title="Ready to query"
            description="Choose one or more filters and run a query. Counts below 10 are refused, with no number shown."
          />
        )}

        {!queryLoading && !queryError && result?.status === 'ok' && (
          <div className="cb-pane p-6">
            <Badge tone="good">
              <ShieldCheck size={14} aria-hidden="true" /> Allowed
            </Badge>
            <p className="mt-4 text-[64px] leading-none font-semibold tracking-[-0.04em]">
              {formatNumber(result.count)}
            </p>
            <p className="cb-muted mt-2">distinct matching patients</p>
            <AppliedFilters lines={appliedSummary} />
          </div>
        )}

        {!queryLoading && !queryError && result?.status === 'refused' && (
          <div className="cb-pane p-6 outline-2 -outline-offset-2 outline-[var(--cb-down)] outline-dashed">
            <Badge tone="bad">
              <ShieldX size={14} aria-hidden="true" /> Refused
            </Badge>
            <h2 className="mt-4 text-xl font-semibold tracking-[-0.01em]">Count withheld for privacy</h2>
            <p className="cb-muted mt-1.5">{result.reason}</p>
            <AppliedFilters lines={appliedSummary} />
          </div>
        )}
      </section>
    </div>
  )
}

function Field({
  label,
  className = '',
  children,
}: {
  label: string
  className?: string
  children: ReactNode
}) {
  return (
    <label className={`grid min-w-0 content-start gap-1.5 ${className}`}>
      <span className="cb-muted text-[13px] font-semibold">{label}</span>
      {children}
    </label>
  )
}

function AppliedFilters({ lines }: { lines: string[] }) {
  return (
    <ul className="cb-muted mt-5 grid gap-1 border-t border-[var(--cb-line)] pt-4 text-[13px]">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  )
}
