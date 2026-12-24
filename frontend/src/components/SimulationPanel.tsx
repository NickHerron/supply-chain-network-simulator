import { useState } from 'react'
import type { Disruption, Entity, Relationship, SimulationResult } from '../types'

type Props = {
  entities: Entity[]
  relationships: Relationship[]
  disruptions: Disruption[]
  selectedEntity: Entity | null
  selectedRelationship: Relationship | null
  result: SimulationResult | null
  busy: boolean
  onAdd: (payload: {
    kind: 'delay' | 'shortage' | 'disruption'
    target_kind: 'entity' | 'relationship'
    target_id: string
    extra_lead_time_days?: number
    remaining_capacity_pct?: number
    note?: string
  }) => Promise<void>
  onRemove: (id: string) => Promise<void>
  onClear: () => Promise<void>
  onRun: () => Promise<void>
}

export function SimulationPanel({
  entities,
  relationships,
  disruptions,
  selectedEntity,
  selectedRelationship,
  result,
  busy,
  onAdd,
  onRemove,
  onClear,
  onRun,
}: Props) {
  const [kind, setKind] = useState<'delay' | 'shortage' | 'disruption'>('disruption')
  const [extraDays, setExtraDays] = useState(5)
  const [remainingPct, setRemainingPct] = useState(40)
  const target = selectedRelationship
    ? { kind: 'relationship' as const, id: selectedRelationship.id, label: 'selected lane' }
    : selectedEntity
      ? { kind: 'entity' as const, id: selectedEntity.id, label: selectedEntity.name }
      : null

  function targetLabel(disruption: Disruption) {
    if (disruption.target_kind === 'entity') {
      return entities.find((entity) => entity.id === disruption.target_id)?.name ?? disruption.target_id
    }
    const lane = relationships.find((rel) => rel.id === disruption.target_id)
    if (!lane) return disruption.target_id
    const source = entities.find((entity) => entity.id === lane.source_id)?.name
    const dest = entities.find((entity) => entity.id === lane.target_id)?.name
    return `${source} → ${dest}`
  }

  return (
    <section className="stack simulation">
      <h2>Disruption bench</h2>
      <p className="muted">
        Delays add days to a lane. Shortages leave a percent of capacity. A disruption takes a firm or lane offline.
        On-time fill requires path lead time within the customer tolerance.
      </p>
      <label>
        Event
        <select value={kind} onChange={(event) => setKind(event.target.value as typeof kind)}>
          <option value="disruption">Supplier or lane disruption</option>
          <option value="delay">Transportation delay</option>
          <option value="shortage">Supply shortage</option>
        </select>
      </label>
      {kind === 'delay' && (
        <label>
          Extra lead time (days)
          <input type="number" value={extraDays} onChange={(event) => setExtraDays(Number(event.target.value))} />
        </label>
      )}
      {kind === 'shortage' && (
        <label>
          Remaining capacity (%)
          <input
            type="number"
            value={remainingPct}
            onChange={(event) => setRemainingPct(Number(event.target.value))}
          />
        </label>
      )}
      <p className="muted">
        Target: {target ? target.label : 'select a firm or lane on the map'}
        {kind === 'delay' ? ' · delays apply to lanes only' : ''}
      </p>
      <div className="row">
        <button
          type="button"
          disabled={busy || !target || (kind === 'delay' && target.kind !== 'relationship')}
          onClick={() => {
            if (!target) return
            void onAdd({
              kind,
              target_kind: target.kind,
              target_id: target.id,
              extra_lead_time_days: extraDays,
              remaining_capacity_pct: remainingPct,
            })
          }}
        >
          Apply event
        </button>
        <button type="button" disabled={busy} onClick={() => void onRun()}>
          Run simulation
        </button>
        <button type="button" disabled={busy || disruptions.length === 0} onClick={() => void onClear()}>
          Clear events
        </button>
      </div>
      <ul className="event-list">
        {disruptions.length === 0 && <li className="muted">No events on this scenario.</li>}
        {disruptions.map((disruption) => (
          <li key={disruption.id}>
            <span>
              {disruption.kind} · {targetLabel(disruption)}
              {disruption.kind === 'delay' ? ` · +${disruption.extra_lead_time_days}d` : ''}
              {disruption.kind === 'shortage' ? ` · ${disruption.remaining_capacity_pct}% left` : ''}
            </span>
            <button type="button" className="danger" disabled={busy} onClick={() => void onRemove(disruption.id)}>
              Remove
            </button>
          </li>
        ))}
      </ul>
      {result && (
        <div className="metrics">
          <Metric label="Service level" value={`${Math.round(result.metrics.service_level * 1000) / 10}%`} />
          <Metric label="Unmet demand" value={`${result.metrics.unmet_demand} units`} />
          <Metric
            label="Added lead time"
            value={
              result.metrics.added_lead_time_days == null
                ? 'n/a'
                : `${result.metrics.added_lead_time_days} days`
            }
          />
          <Metric label="Fulfilled" value={`${result.metrics.fulfilled_demand} / ${result.metrics.total_demand}`} />
          <table>
            <thead>
              <tr>
                <th>Customer</th>
                <th>Filled</th>
                <th>Unmet</th>
                <th>Lead time</th>
              </tr>
            </thead>
            <tbody>
              {result.customers.map((customer) => (
                <tr key={customer.customer_id}>
                  <td>{customer.name}</td>
                  <td>{customer.fulfilled}</td>
                  <td>{customer.unmet}</td>
                  <td>{customer.weighted_lead_time_days ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}
