import { useState } from 'react'
import type { Entity, Relationship } from '../types'
import { TYPE_LABEL } from '../types'

type Props = {
  entity: Entity | null
  relationship: Relationship | null
  entities: Entity[]
  busy: boolean
  onSaveEntity: (patch: Partial<Entity>) => Promise<void>
  onDeleteEntity: () => Promise<void>
  onSaveRelationship: (patch: Partial<Relationship>) => Promise<void>
  onDeleteRelationship: () => Promise<void>
}

export function Inspector({
  entity,
  relationship,
  entities,
  busy,
  onSaveEntity,
  onDeleteEntity,
  onSaveRelationship,
  onDeleteRelationship,
}: Props) {
  if (entity) {
    return (
      <EntityForm
        key={entity.id}
        entity={entity}
        busy={busy}
        onSave={onSaveEntity}
        onDelete={onDeleteEntity}
      />
    )
  }
  if (relationship) {
    return (
      <RelationshipForm
        key={relationship.id}
        relationship={relationship}
        entities={entities}
        busy={busy}
        onSave={onSaveRelationship}
        onDelete={onDeleteRelationship}
      />
    )
  }
  return (
    <div className="inspector-empty">
      <h2>Inspector</h2>
      <p>Select a firm or a supply lane on the map. Lane width follows capacity, and the label shows units and lead time.</p>
    </div>
  )
}

function EntityForm({
  entity,
  busy,
  onSave,
  onDelete,
}: {
  entity: Entity
  busy: boolean
  onSave: (patch: Partial<Entity>) => Promise<void>
  onDelete: () => Promise<void>
}) {
  const [draft, setDraft] = useState(entity)

  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        void onSave({
          name: draft.name,
          region: draft.region,
          capacity: draft.capacity,
          demand: draft.demand,
          tolerance_days: draft.tolerance_days,
          notes: draft.notes,
        })
      }}
    >
      <h2>{TYPE_LABEL[entity.entity_type]}</h2>
      <label>
        Name
        <input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
      </label>
      <label>
        Region
        <input value={draft.region} onChange={(event) => setDraft({ ...draft, region: event.target.value })} />
      </label>
      {entity.entity_type === 'customer' ? (
        <>
          <label>
            Demand (units / period)
            <input
              type="number"
              value={draft.demand ?? ''}
              onChange={(event) => setDraft({ ...draft, demand: Number(event.target.value) })}
            />
          </label>
          <label>
            Lead-time tolerance (days)
            <input
              type="number"
              value={draft.tolerance_days ?? ''}
              onChange={(event) => setDraft({ ...draft, tolerance_days: Number(event.target.value) })}
            />
          </label>
        </>
      ) : (
        <label>
          Capacity (units / period)
          <input
            type="number"
            value={draft.capacity ?? ''}
            onChange={(event) => setDraft({ ...draft, capacity: Number(event.target.value) })}
          />
        </label>
      )}
      <label>
        Notes
        <textarea
          rows={3}
          value={draft.notes}
          onChange={(event) => setDraft({ ...draft, notes: event.target.value })}
        />
      </label>
      <div className="row">
        <button type="submit" disabled={busy}>Save firm</button>
        <button type="button" className="danger" disabled={busy} onClick={() => void onDelete()}>
          Remove
        </button>
      </div>
    </form>
  )
}

function RelationshipForm({
  relationship,
  entities,
  busy,
  onSave,
  onDelete,
}: {
  relationship: Relationship
  entities: Entity[]
  busy: boolean
  onSave: (patch: Partial<Relationship>) => Promise<void>
  onDelete: () => Promise<void>
}) {
  const [draft, setDraft] = useState(relationship)
  const source = entities.find((entity) => entity.id === relationship.source_id)
  const target = entities.find((entity) => entity.id === relationship.target_id)

  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault()
        void onSave({
          capacity: draft.capacity,
          lead_time_days: draft.lead_time_days,
          unit_cost: draft.unit_cost,
          reliability: draft.reliability,
          commodity: draft.commodity,
        })
      }}
    >
      <h2>Supply lane</h2>
      <p className="muted">
        {source?.name ?? relationship.source_id} → {target?.name ?? relationship.target_id}
      </p>
      <label>
        Capacity (units / period)
        <input
          type="number"
          value={draft.capacity}
          onChange={(event) => setDraft({ ...draft, capacity: Number(event.target.value) })}
        />
      </label>
      <label>
        Lead time (days)
        <input
          type="number"
          value={draft.lead_time_days}
          onChange={(event) => setDraft({ ...draft, lead_time_days: Number(event.target.value) })}
        />
      </label>
      <label>
        Unit cost
        <input
          type="number"
          step="0.01"
          value={draft.unit_cost}
          onChange={(event) => setDraft({ ...draft, unit_cost: Number(event.target.value) })}
        />
      </label>
      <label>
        Reliability (0–1)
        <input
          type="number"
          step="0.01"
          value={draft.reliability}
          onChange={(event) => setDraft({ ...draft, reliability: Number(event.target.value) })}
        />
      </label>
      <label>
        Commodity
        <input
          value={draft.commodity}
          onChange={(event) => setDraft({ ...draft, commodity: event.target.value })}
        />
      </label>
      <div className="row">
        <button type="submit" disabled={busy}>Save lane</button>
        <button type="button" className="danger" disabled={busy} onClick={() => void onDelete()}>
          Remove
        </button>
      </div>
    </form>
  )
}
