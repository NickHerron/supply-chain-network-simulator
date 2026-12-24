import type { CompareResult, ScenarioListItem } from '../types'

type Props = {
  scenarios: ScenarioListItem[]
  leftId: string
  rightId: string
  result: CompareResult | null
  busy: boolean
  onLeft: (id: string) => void
  onRight: (id: string) => void
  onCompare: () => Promise<void>
}

export function ComparePanel({
  scenarios,
  leftId,
  rightId,
  result,
  busy,
  onLeft,
  onRight,
  onCompare,
}: Props) {
  return (
    <section className="compare">
      <div className="compare-controls">
        <label>
          Left scenario
          <select value={leftId} onChange={(event) => onLeft(event.target.value)}>
            <option value="">Select</option>
            {scenarios.map((item) => (
              <option key={item.id} value={item.id}>{item.name}</option>
            ))}
          </select>
        </label>
        <label>
          Right scenario
          <select value={rightId} onChange={(event) => onRight(event.target.value)}>
            <option value="">Select</option>
            {scenarios.map((item) => (
              <option key={item.id} value={item.id}>{item.name}</option>
            ))}
          </select>
        </label>
        <button type="button" disabled={busy || !leftId || !rightId} onClick={() => void onCompare()}>
          Compare scenarios
        </button>
      </div>
      <p className="muted">
        Comparison uses two stored scenarios. Clone a network, apply a disruption to the copy, then compare the baseline with the disrupted copy.
      </p>
      {result && (
        <div className="compare-grid">
          <ScenarioColumn title={result.left.scenario.name} side={result.left} />
          <ScenarioColumn title={result.right.scenario.name} side={result.right} />
          <div className="compare-card">
            <h3>Right minus left</h3>
            <Delta label="Unmet demand" value={result.deltas.unmet_demand} unit="units" />
            <Delta
              label="Service level"
              value={
                result.deltas.service_level == null
                  ? null
                  : Math.round(result.deltas.service_level * 1000) / 10
              }
              unit="percentage points"
            />
            <Delta label="Weighted lead time" value={result.deltas.weighted_lead_time_days} unit="days" />
            <Delta label="Disconnecting firms" value={result.deltas.disconnecting_node_count} />
          </div>
        </div>
      )}
    </section>
  )
}

function ScenarioColumn({
  title,
  side,
}: {
  title: string
  side: CompareResult['left']
}) {
  const metrics = side.simulation.metrics
  return (
    <div className="compare-card">
      <h3>{title}</h3>
      <p>Service level {Math.round(metrics.service_level * 1000) / 10}%</p>
      <p>Unmet demand {metrics.unmet_demand} units</p>
      <p>Weighted lead time {metrics.weighted_lead_time_days ?? 'n/a'} days</p>
      <p>Added lead time {metrics.added_lead_time_days ?? 'n/a'} days</p>
      <p>Disconnecting firms {side.analysis.metrics.disconnecting_node_count}</p>
      <ul>
        {side.analysis.disconnecting_nodes.map((node) => (
          <li key={node.entity_id}>{node.name}</li>
        ))}
      </ul>
    </div>
  )
}

function Delta({ label, value, unit }: { label: string; value: number | null; unit?: string }) {
  return (
    <p>
      {label}: {value == null ? 'n/a' : value}
      {value != null && unit ? ` ${unit}` : ''}
    </p>
  )
}
