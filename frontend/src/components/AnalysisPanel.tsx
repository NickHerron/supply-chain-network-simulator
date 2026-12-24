import type { AnalysisResult } from '../types'

type Props = {
  result: AnalysisResult | null
  busy: boolean
  onRun: () => Promise<void>
  onFocusRoute: (relationshipIds: string[]) => void
}

export function AnalysisPanel({ result, busy, onRun, onFocusRoute }: Props) {
  return (
    <section className="stack analysis">
      <h2>Resilience</h2>
      <p className="muted">
        A single point of failure is a firm whose removal disconnects a customer from every supplier.
        Alternate routes keep lane and firm capacity, so a thin lane cannot carry a thick one.
      </p>
      <button type="button" disabled={busy} onClick={() => void onRun()}>
        Analyze network
      </button>
      {result && (
        <>
          <div className="metrics">
            <div className="metric">
              <span>Disconnecting firms</span>
              <strong>{result.metrics.disconnecting_node_count}</strong>
            </div>
            <div className="metric">
              <span>Customers with alternates</span>
              <strong>{result.metrics.customers_with_alternate_routes}</strong>
            </div>
          </div>
          <h3>Single points of failure</h3>
          {result.disconnecting_nodes.length === 0 ? (
            <p className="muted">No firm disconnects a currently reachable customer.</p>
          ) : (
            <ul className="event-list">
              {result.disconnecting_nodes.map((node) => (
                <li key={node.entity_id}>
                  <span>
                    {node.name} · cuts {node.disconnected_customers.map((item) => item.name).join(', ')}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <h3>Alternate sourcing routes</h3>
          {result.alternate_routes.map((customer) => (
            <div key={customer.customer_id} className="route-block">
              <strong>
                {customer.name} · {customer.route_count} route{customer.route_count === 1 ? '' : 's'}
              </strong>
              {customer.routes.length === 0 && <p className="muted">No supplier path remains.</p>}
              {customer.routes.map((route, index) => (
                <button
                  key={`${route.supplier_id}-${index}`}
                  type="button"
                  className="route"
                  onClick={() => onFocusRoute(route.relationship_ids)}
                >
                  <span>{route.node_names.join(' → ')}</span>
                  <small>
                    {route.capacity}u · {route.lead_time_days}d · cost {route.unit_cost.toFixed(2)} ·{' '}
                    {route.on_time ? 'on time' : 'beyond tolerance'}
                  </small>
                </button>
              ))}
            </div>
          ))}
        </>
      )}
    </section>
  )
}
