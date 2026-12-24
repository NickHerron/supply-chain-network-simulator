import type {
  ApiError,
  Entity,
  Pack,
  Relationship,
  Scenario,
  ScenarioListItem,
  SimulationResult,
  AnalysisResult,
  CompareResult,
} from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  })
  if (response.status === 204) {
    return undefined as T
  }
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const error = payload as ApiError
    const issueText = error.issues?.map((issue) => issue.message).join(' ')
    throw new Error(issueText || error.detail || `Request failed (${response.status})`)
  }
  return payload as T
}

export const api = {
  packs: () => request<{ packs: Pack[] }>('/api/packs'),
  listScenarios: () => request<{ scenarios: ScenarioListItem[] }>('/api/scenarios'),
  getScenario: (id: string) => request<Scenario>(`/api/scenarios/${id}`),
  createScenario: (body: { name: string; description?: string; pack_id?: string }) =>
    request<Scenario>('/api/scenarios', { method: 'POST', body: JSON.stringify(body) }),
  updateScenario: (id: string, body: { name?: string; description?: string }) =>
    request<Scenario>(`/api/scenarios/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteScenario: (id: string) =>
    request<void>(`/api/scenarios/${id}`, { method: 'DELETE' }),
  cloneScenario: (id: string, name?: string) =>
    request<Scenario>(`/api/scenarios/${id}/clone`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),
  addEntity: (scenarioId: string, body: Partial<Entity> & { name: string; entity_type: Entity['entity_type'] }) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/entities`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateEntity: (scenarioId: string, entityId: string, body: Partial<Entity>) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/entities/${entityId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  deleteEntity: (scenarioId: string, entityId: string) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/entities/${entityId}`, {
      method: 'DELETE',
    }),
  addRelationship: (
    scenarioId: string,
    body: Omit<Relationship, 'id' | 'commodity'> & { commodity?: string },
  ) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/relationships`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateRelationship: (scenarioId: string, relationshipId: string, body: Partial<Relationship>) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/relationships/${relationshipId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  deleteRelationship: (scenarioId: string, relationshipId: string) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/relationships/${relationshipId}`, {
      method: 'DELETE',
    }),
  addDisruption: (
    scenarioId: string,
    body: {
      kind: 'delay' | 'shortage' | 'disruption'
      target_kind: 'entity' | 'relationship'
      target_id: string
      extra_lead_time_days?: number
      remaining_capacity_pct?: number
      note?: string
    },
  ) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/disruptions`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  deleteDisruption: (scenarioId: string, disruptionId: string) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/disruptions/${disruptionId}`, {
      method: 'DELETE',
    }),
  clearDisruptions: (scenarioId: string) =>
    request<Scenario>(`/api/scenarios/${scenarioId}/disruptions`, { method: 'DELETE' }),
  simulate: (scenarioId: string) =>
    request<SimulationResult>(`/api/scenarios/${scenarioId}/simulate`, { method: 'POST' }),
  analyze: (scenarioId: string) =>
    request<AnalysisResult>(`/api/scenarios/${scenarioId}/analysis`),
  compare: (leftId: string, rightId: string) =>
    request<CompareResult>('/api/compare', {
      method: 'POST',
      body: JSON.stringify({ left_id: leftId, right_id: rightId }),
    }),
  reportUrl: (scenarioId: string) => `/api/scenarios/${scenarioId}/report`,
}
