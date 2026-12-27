export interface DateShiftCheck {
  status: 'passed' | 'skipped' | 'not_run'
  shifted: boolean
  answers_match: boolean | null
}

export interface ResearchQuestionResponse {
  question: string
  status: 'ok' | 'refused'
  count?: number
  reason?: string
  date_shift_check: DateShiftCheck
}

export interface CatalogDiagnosis {
  code: string
  description: string
  patient_count: number
}

export interface CatalogDrug {
  name: string
  patient_count: number
}

export interface CatalogLab {
  code: string
  description: string
  unit: string | null
  patient_count: number
}

export interface CatalogResponse {
  diagnoses: CatalogDiagnosis[]
  drugs: CatalogDrug[]
  labs: CatalogLab[]
}

export type LabOp = '>' | '>=' | '<' | '<=' | '='

export interface CountQueryRequest {
  diagnosis_code?: string
  drug?: string
  lab?: {
    code: string
    op: LabOp
    value: number
  }
}

export type CountQueryResponse =
  | { status: 'ok'; count: number }
  | { status: 'refused'; reason: string }

export interface QualityRule {
  rule: string
  file: string
  rows_affected: number
  kind: 'removed' | 'rejected' | 'flag' | 'normalized'
  note: string
}

export interface QualityFileSummary {
  file: string
  read: number
  kept: number
  rejected: number
  removed: number
  rules: QualityRule[]
}

export interface QualityResponse {
  files: QualityFileSummary[]
  rules: QualityRule[]
}

export interface BadInputScenario {
  id: string
  title: string
  expected: string
  actual: string
  passed: boolean
}

export interface BadInputsResponse {
  status: 'ok' | 'not_run'
  has_report: boolean
  all_passed: boolean | null
  scenarios: BadInputScenario[]
  message?: string
}

export interface HealthResponse {
  status: string
}
