import { useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { Inspector } from './components/Inspector'
import { NetworkCanvas } from './components/NetworkCanvas'
import { AnalysisPanel } from './components/AnalysisPanel'
import { ComparePanel } from './components/ComparePanel'
import { SimulationPanel } from './components/SimulationPanel'
import { resetLayeredPositions } from './layout'
import type { AnalysisResult, CompareResult, EntityType, Pack, Scenario, ScenarioListItem, SimulationResult } from './types'
import { ENTITY_TYPES, TYPE_LABEL } from './types'

type Selection = { kind: 'entity' | 'relationship'; id: string } | null

const emptyEntity = {
  name: '',
  entity_type: 'supplier' as EntityType,
  region: '',
  capacity: 50,
  demand: 30,
  tolerance_days: 21,
}

export default function App() {
  const [packs, setPacks] = useState<Pack[]>([])
  const [scenarios, setScenarios] = useState<ScenarioListItem[]>([])
  const [scenario, setScenario] = useState<Scenario | null>(null)
  const [selection, setSelection] = useState<Selection>(null)
  const [connectFrom, setConnectFrom] = useState<string | null>(null)
  const [connectMode, setConnectMode] = useState(false)
  const [laneDraft, setLaneDraft] = useState({
    capacity: 40,
    lead_time_days: 3,
    unit_cost: 2.5,
    reliability: 0.95,
  })
  const [pendingTarget, setPendingTarget] = useState<string | null>(null)
  const [entityDraft, setEntityDraft] = useState(emptyEntity)
  const [status, setStatus] = useState('Loading network bench…')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [simulation, setSimulation] = useState<SimulationResult | null>(null)
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
  const [focusedRoute, setFocusedRoute] = useState<string[]>([])
  const [view, setView] = useState<'bench' | 'compare'>('bench')
  const [leftId, setLeftId] = useState('')
  const [rightId, setRightId] = useState('')
  const [comparison, setComparison] = useState<CompareResult | null>(null)

  const selectedEntity = useMemo(() => {
    if (!scenario || selection?.kind !== 'entity') return null
    return scenario.network.entities.find((entity) => entity.id === selection.id) ?? null
  }, [scenario, selection])

  const selectedRelationship = useMemo(() => {
    if (!scenario || selection?.kind !== 'relationship') return null
    return scenario.network.relationships.find((rel) => rel.id === selection.id) ?? null
  }, [scenario, selection])

  async function refreshList(selectId?: string) {
    const listed = await api.listScenarios()
    setScenarios(listed.scenarios)
    const nextId = selectId ?? scenario?.id ?? listed.scenarios[0]?.id
    if (nextId) {
      const loaded = await api.getScenario(nextId)
      setScenario(loaded)
      setSimulation(null)
      setAnalysis(null)
      setFocusedRoute([])
    } else {
      setScenario(null)
      setSimulation(null)
      setAnalysis(null)
    }
  }

  useEffect(() => {
    void (async () => {
      try {
        const [packPayload] = await Promise.all([api.packs(), refreshList()])
        setPacks(packPayload.packs)
        setStatus('Ready')
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Could not reach the API.')
        setStatus('API unavailable')
      } finally {
        setLoading(false)
      }
    })()
    // Initial load only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function run(action: () => Promise<void>, ok: string) {
    setBusy(true)
    setError(null)
    try {
      await action()
      setStatus(ok)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The edit was rejected.')
    } finally {
      setBusy(false)
    }
  }

  function applyScenario(next: Scenario) {
    setScenario(next)
    setScenarios((current) => {
      const item = {
        id: next.id,
        name: next.name,
        description: next.description,
        pack_id: next.pack_id,
        created_at: next.created_at,
        updated_at: next.updated_at,
        entity_count: next.summary.entity_count,
        relationship_count: next.summary.relationship_count,
      }
      const others = current.filter((entry) => entry.id !== next.id)
      return [item, ...others]
    })
  }

  async function loadPack(pack: Pack) {
    await run(async () => {
      const created = await api.createScenario({ name: pack.name, pack_id: pack.id })
      applyScenario(created)
      setSelection(null)
    }, `Loaded ${pack.name}`)
  }

  async function createBlank() {
    await run(async () => {
      const created = await api.createScenario({ name: 'Untitled network' })
      applyScenario(created)
      setSelection(null)
    }, 'Created an empty network')
  }

  async function selectScenario(id: string) {
    await run(async () => {
      setScenario(await api.getScenario(id))
      setSimulation(null)
      setAnalysis(null)
      setFocusedRoute([])
      setSelection(null)
      setConnectFrom(null)
      setPendingTarget(null)
    }, 'Scenario loaded')
  }

  async function addEntity() {
    if (!scenario) return
    await run(async () => {
      const body =
        entityDraft.entity_type === 'customer'
          ? {
              name: entityDraft.name,
              entity_type: entityDraft.entity_type,
              region: entityDraft.region,
              demand: entityDraft.demand,
              tolerance_days: entityDraft.tolerance_days,
            }
          : {
              name: entityDraft.name,
              entity_type: entityDraft.entity_type,
              region: entityDraft.region,
              capacity: entityDraft.capacity,
            }
      const next = await api.addEntity(scenario.id, body)
      applyScenario(next)
      setEntityDraft({ ...emptyEntity, entity_type: entityDraft.entity_type })
    }, 'Firm added')
  }

  function handleNodeTap(entityId: string) {
    if (!connectMode) {
      setSelection({ kind: 'entity', id: entityId })
      return
    }
    if (!connectFrom) {
      setConnectFrom(entityId)
      setSelection({ kind: 'entity', id: entityId })
      setStatus('Select the downstream firm for this lane')
      return
    }
    if (connectFrom === entityId) return
    setPendingTarget(entityId)
  }

  async function confirmLane() {
    if (!scenario || !connectFrom || !pendingTarget) return
    await run(async () => {
      const next = await api.addRelationship(scenario.id, {
        source_id: connectFrom,
        target_id: pendingTarget,
        ...laneDraft,
      })
      applyScenario(next)
      setConnectFrom(null)
      setPendingTarget(null)
      setConnectMode(false)
    }, 'Supply lane added')
  }

  async function resetLayout() {
    if (!scenario) return
    await run(async () => {
      const positions = resetLayeredPositions(scenario.network)
      let next = scenario
      for (const entity of scenario.network.entities) {
        const point = positions[entity.id]
        next = await api.updateEntity(scenario.id, entity.id, { x: point.x, y: point.y })
      }
      applyScenario(next)
    }, 'Echelon layout restored')
  }

  const disconnected = scenario?.summary.disconnected_customers ?? []

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <p className="eyebrow">Teaching model · not a live optimizer</p>
          <h1>Supply Chain Network Simulator</h1>
        </div>
        <div className="topbar-controls">
          <label>
            Scenario
            <select
              value={scenario?.id ?? ''}
              onChange={(event) => void selectScenario(event.target.value)}
              disabled={!scenarios.length || busy}
            >
              {!scenarios.length && <option value="">No saved networks</option>}
              {scenarios.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={() => void createBlank()} disabled={busy}>
            Empty network
          </button>
          <button
            type="button"
            disabled={busy || !scenario}
            onClick={() => {
              if (!scenario) return
              void run(async () => {
                const cloned = await api.cloneScenario(scenario.id, `${scenario.name} copy`)
                applyScenario(cloned)
                setLeftId(scenario.id)
                setRightId(cloned.id)
              }, 'Scenario cloned')
            }}
          >
            Clone scenario
          </button>
          <button
            type="button"
            className={view === 'compare' ? 'active' : ''}
            onClick={() => setView(view === 'compare' ? 'bench' : 'compare')}
          >
            {view === 'compare' ? 'Back to bench' : 'Compare scenarios'}
          </button>
          {scenario && (
            <a className="report-link" href={api.reportUrl(scenario.id)} target="_blank" rel="noreferrer">
              Export report
            </a>
          )}
        </div>
      </header>

      <p className="banner">
        Edit a directed network of suppliers, manufacturers, distributors, and customers.
        Each lane carries capacity, lead time, unit cost, and reliability. This bench is a
        classroom model of graph structure and disruption, not a purchasing recommendation.
      </p>

      {error && <p className="error sticky-error" role="alert">{error}</p>}

      <section className="packs">
        {packs.map((pack) => (
          <button key={pack.id} type="button" className="pack" onClick={() => void loadPack(pack)} disabled={busy}>
            <strong>{pack.name}</strong>
            <span>{pack.description}</span>
          </button>
        ))}
      </section>

      {view === 'compare' ? (
        <ComparePanel
          scenarios={scenarios}
          leftId={leftId}
          rightId={rightId}
          result={comparison}
          busy={busy}
          onLeft={setLeftId}
          onRight={setRightId}
          onCompare={async () => {
            await run(async () => {
              setComparison(await api.compare(leftId, rightId))
            }, 'Comparison complete')
          }}
        />
      ) : loading ? (
        <p className="muted pad">Loading saved networks…</p>
      ) : !scenario ? (
        <section className="empty">
          <h2>No network on the bench</h2>
          <p>Load a teaching pack or start an empty network, then add firms and lanes.</p>
        </section>
      ) : (
        <div className="workspace">
          <aside className="rail">
            <h2>Firms</h2>
            {ENTITY_TYPES.map((type) => (
              <div key={type} className="echelon-block">
                <h3>{TYPE_LABEL[type]}</h3>
                <ul>
                  {scenario.network.entities
                    .filter((entity) => entity.entity_type === type)
                    .map((entity) => (
                      <li key={entity.id}>
                        <button
                          type="button"
                          className={selection?.id === entity.id ? 'active' : ''}
                          onClick={() => setSelection({ kind: 'entity', id: entity.id })}
                        >
                          <span>{entity.name}</span>
                          <small>
                            {entity.entity_type === 'customer'
                              ? `${entity.demand} demand`
                              : `${entity.capacity} cap`}
                          </small>
                        </button>
                      </li>
                    ))}
                </ul>
              </div>
            ))}

            <form
              className="stack add-form"
              onSubmit={(event) => {
                event.preventDefault()
                void addEntity()
              }}
            >
              <h3>Add firm</h3>
              <label>
                Name
                <input
                  required
                  value={entityDraft.name}
                  onChange={(event) => setEntityDraft({ ...entityDraft, name: event.target.value })}
                />
              </label>
              <label>
                Type
                <select
                  value={entityDraft.entity_type}
                  onChange={(event) =>
                    setEntityDraft({ ...entityDraft, entity_type: event.target.value as EntityType })
                  }
                >
                  {ENTITY_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {TYPE_LABEL[type]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Region
                <input
                  value={entityDraft.region}
                  onChange={(event) => setEntityDraft({ ...entityDraft, region: event.target.value })}
                />
              </label>
              {entityDraft.entity_type === 'customer' ? (
                <label>
                  Demand
                  <input
                    type="number"
                    value={entityDraft.demand}
                    onChange={(event) =>
                      setEntityDraft({ ...entityDraft, demand: Number(event.target.value) })
                    }
                  />
                </label>
              ) : (
                <label>
                  Capacity
                  <input
                    type="number"
                    value={entityDraft.capacity}
                    onChange={(event) =>
                      setEntityDraft({ ...entityDraft, capacity: Number(event.target.value) })
                    }
                  />
                </label>
              )}
              <button type="submit" disabled={busy}>Add to network</button>
            </form>
          </aside>

          <main className="stage">
            <div className="stage-toolbar">
              <button
                type="button"
                className={connectMode ? 'active' : ''}
                onClick={() => {
                  setConnectMode((value) => !value)
                  setConnectFrom(null)
                  setPendingTarget(null)
                }}
              >
                {connectMode ? 'Cancel lane' : 'Draw supply lane'}
              </button>
              <button type="button" onClick={() => void resetLayout()} disabled={busy}>
                Reset echelon layout
              </button>
              <span className="muted">
                {scenario.summary.entity_count} firms · {scenario.summary.relationship_count} lanes ·{' '}
                {scenario.summary.total_demand} units demanded
              </span>
            </div>
            {connectMode && (
              <p className="hint">
                Click an upstream firm, then a downstream firm. Flow may only move supplier →
                manufacturer → distributor → customer, with the documented skips.
              </p>
            )}
            {disconnected.length > 0 && (
              <p className="warn">
                {disconnected.length} customer{disconnected.length === 1 ? '' : 's'} cannot be
                reached from any supplier.
              </p>
            )}
            {scenario.network.entities.length === 0 ? (
              <div className="empty inset">
                <h2>Empty network</h2>
                <p>Add a supplier first, then connect downstream firms.</p>
              </div>
            ) : (
              <NetworkCanvas
                network={scenario.network}
                selectedId={selection?.id ?? null}
                connectFrom={connectFrom}
                offlineIds={[
                  ...(simulation?.offline_entity_ids ?? []),
                  ...(simulation?.offline_relationship_ids ?? []),
                ]}
                unmetIds={(simulation?.customers ?? [])
                  .filter((customer) => customer.unmet > 0)
                  .map((customer) => customer.customer_id)}
                highlightIds={[
                  ...(focusedRoute.length
                    ? focusedRoute
                    : (simulation?.allocations ?? []).flatMap((item) => item.relationship_ids)),
                  ...(analysis?.disconnecting_node_ids ?? []),
                ]}
                onSelect={(kind, id) => setSelection(kind && id ? { kind, id } : null)}
                onNodeTap={handleNodeTap}
                onMove={(entityId, x, y) => {
                  if (!scenario) return
                  void api.updateEntity(scenario.id, entityId, { x, y }).then(applyScenario).catch((err) => {
                    setError(err instanceof Error ? err.message : 'Could not save position.')
                  })
                }}
              />
            )}
            {pendingTarget && connectFrom && (
              <form
                className="lane-dialog stack"
                id="lane-dialog"
                onSubmit={(event) => {
                  event.preventDefault()
                  void confirmLane()
                }}
              >
                <h3>New supply lane</h3>
                <label>
                  Capacity
                  <input
                    type="number"
                    value={laneDraft.capacity}
                    onChange={(event) =>
                      setLaneDraft({ ...laneDraft, capacity: Number(event.target.value) })
                    }
                  />
                </label>
                <label>
                  Lead time (days)
                  <input
                    type="number"
                    value={laneDraft.lead_time_days}
                    onChange={(event) =>
                      setLaneDraft({ ...laneDraft, lead_time_days: Number(event.target.value) })
                    }
                  />
                </label>
                <label>
                  Unit cost
                  <input
                    type="number"
                    step="0.01"
                    value={laneDraft.unit_cost}
                    onChange={(event) =>
                      setLaneDraft({ ...laneDraft, unit_cost: Number(event.target.value) })
                    }
                  />
                </label>
                <label>
                  Reliability
                  <input
                    type="number"
                    step="0.01"
                    value={laneDraft.reliability}
                    onChange={(event) =>
                      setLaneDraft({ ...laneDraft, reliability: Number(event.target.value) })
                    }
                  />
                </label>
                <div className="row">
                  <button type="submit" disabled={busy}>Create lane</button>
                  <button type="button" onClick={() => setPendingTarget(null)}>Back</button>
                </div>
              </form>
            )}
          </main>

          <aside className="inspector">
            <Inspector
              entity={selectedEntity}
              relationship={selectedRelationship}
              entities={scenario.network.entities}
              busy={busy}
              onSaveEntity={async (patch) => {
                if (!selectedEntity) return
                await run(async () => {
                  applyScenario(await api.updateEntity(scenario.id, selectedEntity.id, patch))
                }, 'Firm updated')
              }}
              onDeleteEntity={async () => {
                if (!selectedEntity) return
                if (!window.confirm(`Remove ${selectedEntity.name} and its lanes?`)) return
                await run(async () => {
                  applyScenario(await api.deleteEntity(scenario.id, selectedEntity.id))
                  setSelection(null)
                }, 'Firm removed')
              }}
              onSaveRelationship={async (patch) => {
                if (!selectedRelationship) return
                await run(async () => {
                  applyScenario(
                    await api.updateRelationship(scenario.id, selectedRelationship.id, patch),
                  )
                }, 'Lane updated')
              }}
              onDeleteRelationship={async () => {
                if (!selectedRelationship) return
                if (!window.confirm('Remove this supply lane?')) return
                await run(async () => {
                  applyScenario(
                    await api.deleteRelationship(scenario.id, selectedRelationship.id),
                  )
                  setSelection(null)
                }, 'Lane removed')
              }}
            />
            <SimulationPanel
              entities={scenario.network.entities}
              relationships={scenario.network.relationships}
              disruptions={scenario.disruptions ?? []}
              selectedEntity={selectedEntity}
              selectedRelationship={selectedRelationship}
              result={simulation}
              busy={busy}
              onAdd={async (payload) => {
                await run(async () => {
                  applyScenario(await api.addDisruption(scenario.id, payload))
                  setSimulation(await api.simulate(scenario.id))
                  setAnalysis(await api.analyze(scenario.id))
                }, 'Event applied and simulated')
              }}
              onRemove={async (id) => {
                await run(async () => {
                  applyScenario(await api.deleteDisruption(scenario.id, id))
                  setSimulation(await api.simulate(scenario.id))
                }, 'Event removed')
              }}
              onClear={async () => {
                await run(async () => {
                  applyScenario(await api.clearDisruptions(scenario.id))
                  setSimulation(await api.simulate(scenario.id))
                }, 'Events cleared')
              }}
              onRun={async () => {
                await run(async () => {
                  setSimulation(await api.simulate(scenario.id))
                }, 'Simulation complete')
              }}
            />
            <AnalysisPanel
              result={analysis}
              busy={busy}
              onRun={async () => {
                await run(async () => {
                  setAnalysis(await api.analyze(scenario.id))
                }, 'Resilience analysis complete')
              }}
              onFocusRoute={(relationshipIds) => setFocusedRoute(relationshipIds)}
            />
            <p className="status">{status}</p>
          </aside>
        </div>
      )}
    </div>
  )
}
