import type {
  BadInputsResponse,
  CatalogResponse,
  CountQueryRequest,
  CountQueryResponse,
  HealthResponse,
  QualityResponse,
  ResearchQuestionResponse,
} from './types'

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!response.ok) {
    let message = `Request failed (HTTP ${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') {
        message = data.detail
      } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
        message = data.detail
          .map((item: { msg?: string }) => item.msg ?? 'Invalid input')
          .join('; ')
      }
    } catch {
      // Keep fallback message when body is not JSON.
    }
    throw new Error(message)
  }

  return (await response.json()) as T
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/health')
}

export function fetchResearchQuestion(): Promise<ResearchQuestionResponse> {
  return requestJson<ResearchQuestionResponse>('/api/research-question')
}

export function fetchQuality(): Promise<QualityResponse> {
  return requestJson<QualityResponse>('/api/quality')
}

export function fetchCatalog(): Promise<CatalogResponse> {
  return requestJson<CatalogResponse>('/api/catalog')
}

export function postCountQuery(payload: CountQueryRequest): Promise<CountQueryResponse> {
  return requestJson<CountQueryResponse>('/api/query/count', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchBadInputs(): Promise<BadInputsResponse> {
  return requestJson<BadInputsResponse>('/api/bad-inputs')
}
