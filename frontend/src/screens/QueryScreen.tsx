import { type FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { fetchCatalog, postCountQuery } from '../api'
import { Badge, EmptyState, ErrorState, formatNumber, LoadingState } from '../components/States'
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
    <div className="grid gap-6 lg:grid-cols-12">
      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-7"
      >
        <div>
          <h2 className="text-base font-semibold text-slate-900">Count query builder</h2>
          <p className="mt-1 text-xs text-slate-500">
            Combine filters with AND. Dropdowns list only items with at least 10 distinct patients.
          </p>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="diagnosis" className="block text-xs font-medium text-slate-700">
            Diagnosis (SNOMED)
          </label>
          <select
            id="diagnosis"
            value={diagnosisCode}
            onChange={(e) => setDiagnosisCode(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
          >
            <option value="">Any diagnosis</option>
            {catalog.diagnoses.map((d) => (
              <option key={d.code} value={d.code}>
                {d.description} ({d.code}) — {formatNumber(d.patient_count)} pts
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="drug" className="block text-xs font-medium text-slate-700">
            Medication ingredient
          </label>
          <select
            id="drug"
            value={drug}
            onChange={(e) => setDrug(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
          >
            <option value="">Any medication</option>
            {catalog.drugs.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name} — {formatNumber(d.patient_count)} pts
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-4">
          <label htmlFor="lab-code" className="block text-xs font-medium text-slate-700">
            Numeric lab filter (LOINC)
          </label>
          <select
            id="lab-code"
            value={labCode}
            onChange={(e) => {
              const next = e.target.value
              setLabCode(next)
              if (!next) {
                setLabOp('>')
                setLabValue('')
              }
            }}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
          >
            <option value="">No lab filter</option>
            {catalog.labs.map((l) => (
              <option key={l.code} value={l.code}>
                {l.description} ({l.code}){l.unit ? ` [${l.unit}]` : ''}
              </option>
            ))}
          </select>

          <div className="grid grid-cols-3 gap-3 pt-1">
            <div>
              <label htmlFor="lab-op" className="block text-[11px] font-medium text-slate-500">
                Operator
              </label>
              <select
                id="lab-op"
                value={labOp}
                onChange={(e) => setLabOp(e.target.value as LabOp)}
                disabled={!labCode}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 disabled:bg-slate-100 disabled:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
              >
                {LAB_OPERATORS.map((op) => (
                  <option key={op} value={op}>
                    {op}
                  </option>
                ))}
              </select>
            </div>
            <div className="col-span-2">
              <label htmlFor="lab-value" className="block text-[11px] font-medium text-slate-500">
                Value {selectedLab?.unit ? `(${selectedLab.unit})` : ''}
              </label>
              <input
                id="lab-value"
                type="number"
                step="any"
                value={labValue}
                onChange={(e) => setLabValue(e.target.value)}
                disabled={!labCode}
                placeholder={labCode ? 'e.g. 5.7' : 'Select a lab first'}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 tabular-nums disabled:bg-slate-100 disabled:text-slate-400 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
              />
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <button
            type="submit"
            disabled={queryLoading}
            className="inline-flex items-center justify-center rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-teal-800 disabled:opacity-60"
          >
            {queryLoading ? 'Running...' : 'Run count query'}
          </button>
          <button
            type="button"
            onClick={handleExample}
            className="rounded-lg border border-teal-200 bg-teal-50 px-4 py-2 text-sm font-medium text-teal-800 transition hover:bg-teal-100"
          >
            Example
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
          >
            Clear
          </button>
        </div>
      </form>

      <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5">
        <h3 className="text-sm font-semibold text-slate-900">Result</h3>

        <div className="mt-4 flex flex-1 flex-col justify-center">
          {queryLoading && <LoadingState label="Executing guarded count query..." />}

          {!queryLoading && queryError && (
            <ErrorState title="Query error" message={queryError} />
          )}

          {!queryLoading && !queryError && !result && (
            <EmptyState
              title="Ready to query"
              description="Choose one or more filters on the left and run a query. Counts below 10 are automatically refused with no number."
            />
          )}

          {!queryLoading && !queryError && result?.status === 'ok' && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/60 p-6">
              <Badge tone="emerald">Allowed</Badge>
              <div className="mt-3 text-5xl font-semibold tracking-tight text-slate-900 tabular-nums">
                {formatNumber(result.count)}
              </div>
              <div className="mt-1 text-xs font-medium text-slate-600">
                Distinct matching patients
              </div>
              <ul className="mt-4 space-y-1 border-t border-teal-200/80 pt-3 text-xs text-slate-700">
                {appliedSummary.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
          )}

          {!queryLoading && !queryError && result?.status === 'refused' && (
            <div
              className="rounded-xl border border-rose-200 bg-rose-50/80 p-6"
              role="status"
              aria-live="polite"
            >
              <Badge tone="rose">Refused</Badge>
              <h4 className="mt-3 text-base font-semibold text-rose-950">
                Count suppressed for privacy
              </h4>
              <p className="mt-1.5 text-sm text-rose-900">{result.reason}</p>
              <ul className="mt-4 space-y-1 border-t border-rose-200 pt-3 text-xs text-rose-800">
                {appliedSummary.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
