export type EntityType = 'supplier' | 'manufacturer' | 'distributor' | 'customer'

export type Entity = {
  id: string
  name: string
  entity_type: EntityType
  region: string
  capacity: number | null
  demand: number | null
  tolerance_days: number | null
  notes: string
  x: number | null
  y: number | null
}

export type Relationship = {
  id: string
  source_id: string
  target_id: string
  capacity: number
  lead_time_days: number
  unit_cost: number
  reliability: number
  commodity: string
}

export type Network = {
  entities: Entity[]
  relationships: Relationship[]
}

export type ScenarioSummary = {
  entity_count: number
  relationship_count: number
  counts_by_type: Record<EntityType, number>
  total_demand: number
  disconnected_customers: string[]
  valid: boolean
  issues: { code: string; message: string; path: string }[]
}

export type ScenarioListItem = {
  id: string
  name: string
  description: string
  pack_id: string | null
  created_at: string
  updated_at: string
  entity_count: number
  relationship_count: number
}

export type DisruptionKind = 'delay' | 'shortage' | 'disruption'

export type Disruption = {
  id: string
  kind: DisruptionKind
  target_kind: 'entity' | 'relationship'
  target_id: string
  extra_lead_time_days: number
  remaining_capacity_pct: number
  note: string
}

export type Scenario = ScenarioListItem & {
  network: Network
  summary: ScenarioSummary
  disruptions: Disruption[]
}

export type CustomerResult = {
  customer_id: string
  name: string
  demand: number
  fulfilled: number
  unmet: number
  service_level: number
  weighted_lead_time_days: number | null
  tolerance_days: number
  reachable: boolean
}

export type CompareResult = {
  left: {
    scenario: { id: string; name: string; description: string }
    simulation: SimulationResult
    analysis: AnalysisResult
  }
  right: {
    scenario: { id: string; name: string; description: string }
    simulation: SimulationResult
    analysis: AnalysisResult
  }
  deltas: {
    unmet_demand: number | null
    service_level: number | null
    weighted_lead_time_days: number | null
    added_lead_time_days: number | null
    disconnecting_node_count: number
  }
}

export type AnalysisResult = {
  scenario_id: string
  disconnecting_nodes: {
    entity_id: string
    name: string
    entity_type: string
    region: string
    disconnected_customers: { customer_id: string; name: string }[]
  }[]
  disconnecting_node_ids: string[]
  alternate_routes: {
    customer_id: string
    name: string
    demand: number
    tolerance_days: number
    route_count: number
    on_time_route_count: number
    routes: {
      supplier_id: string
      supplier_name: string
      node_names: string[]
      relationship_ids: string[]
      capacity: number
      lead_time_days: number
      unit_cost: number
      reliability: number
      on_time: boolean
    }[]
  }[]
  metrics: {
    disconnecting_node_count: number
    customers_with_alternate_routes: number
    customers_without_route: number
    unmet_demand: number
    service_level: number
  }
}

export type SimulationResult = {
  scenario_id: string
  metrics: {
    total_demand: number
    fulfilled_demand: number
    unmet_demand: number
    service_level: number
    weighted_lead_time_days: number | null
    added_lead_time_days: number | null
    total_cost: number
    allocation_count: number
    service_level_delta: number
  }
  baseline: {
    unmet_demand: number
    service_level: number
    weighted_lead_time_days: number | null
  }
  customers: CustomerResult[]
  allocations: {
    customer_id: string
    supplier_id: string
    node_ids: string[]
    relationship_ids: string[]
    quantity: number
    lead_time_days: number
    unit_cost: number
  }[]
  offline_entity_ids: string[]
  offline_relationship_ids: string[]
  assumptions: Record<string, string>
}

export type Pack = {
  id: string
  name: string
  description: string
}

export type ApiError = {
  detail: string
  issues?: { code: string; message: string; path: string }[]
}

export const ENTITY_TYPES: EntityType[] = [
  'supplier',
  'manufacturer',
  'distributor',
  'customer',
]

export const TYPE_LABEL: Record<EntityType, string> = {
  supplier: 'Supplier',
  manufacturer: 'Manufacturer',
  distributor: 'Distributor',
  customer: 'Customer',
}
