import { useEffect, useRef } from 'react'
import cytoscape, { type Core, type EventObject } from 'cytoscape'
import { layeredPositions } from '../layout'
import type { Network } from '../types'

type Props = {
  network: Network
  selectedId: string | null
  connectFrom: string | null
  highlightIds?: string[]
  offlineIds?: string[]
  unmetIds?: string[]
  onSelect: (kind: 'entity' | 'relationship' | null, id: string | null) => void
  onNodeTap: (entityId: string) => void
  onMove: (entityId: string, x: number, y: number) => void
}

const TYPE_COLOR: Record<string, string> = {
  supplier: '#9a4d12',
  manufacturer: '#1f4e79',
  distributor: '#0e6b67',
  customer: '#3d3832',
}

export function NetworkCanvas({
  network,
  selectedId,
  connectFrom,
  highlightIds = [],
  offlineIds = [],
  unmetIds = [],
  onSelect,
  onNodeTap,
  onMove,
}: Props) {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const cyRef = useRef<Core | null>(null)
  const handlers = useRef({ onSelect, onNodeTap, onMove })

  useEffect(() => {
    handlers.current = { onSelect, onNodeTap, onMove }
  }, [onSelect, onNodeTap, onMove])

  useEffect(() => {
    if (!hostRef.current) return
    const cy = cytoscape({
      container: hostRef.current,
      boxSelectionEnabled: false,
      autoungrabify: false,
      wheelSensitivity: 0.2,
      style: [
        {
          selector: 'node',
          style: {
            shape: 'round-rectangle',
            width: 148,
            height: 54,
            label: 'data(label)',
            'text-wrap': 'wrap',
            'text-max-width': '132px',
            'font-size': 12,
            'font-family': 'Georgia, serif',
            color: '#f7f3ea',
            'text-valign': 'center',
            'text-halign': 'center',
            'background-color': 'data(color)',
            'border-width': 2,
            'border-color': '#1d2420',
          },
        },
        {
          selector: 'node.selected',
          style: {
            'border-width': 4,
            'border-color': '#8c2f1b',
          },
        },
        {
          selector: 'node.connect',
          style: {
            'border-width': 4,
            'border-color': '#c46a2b',
          },
        },
        {
          selector: 'node.highlight',
          style: {
            'border-color': '#8c2f1b',
            'border-width': 4,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 'data(width)',
            'curve-style': 'bezier',
            'target-arrow-shape': 'triangle',
            'line-color': '#6d6456',
            'target-arrow-color': '#6d6456',
            label: 'data(label)',
            'font-size': 9,
            color: '#3d3832',
            'text-background-color': '#f7f3ea',
            'text-background-opacity': 0.9,
            'text-background-padding': '2px',
          },
        },
        {
          selector: 'node.offline',
          style: {
            'background-color': '#8c2f1b',
            'border-color': '#4a160c',
          },
        },
        {
          selector: 'node.unmet',
          style: {
            'border-color': '#8c2f1b',
            'border-width': 4,
          },
        },
        {
          selector: 'edge.offline',
          style: {
            'line-style': 'dashed',
            'line-color': '#8c2f1b',
            'target-arrow-color': '#8c2f1b',
          },
        },
        {
          selector: 'edge.highlight',
          style: {
            'line-color': '#8c2f1b',
            'target-arrow-color': '#8c2f1b',
            width: 5,
          },
        },
        {
          selector: 'edge.selected',
          style: {
            'line-color': '#8c2f1b',
            'target-arrow-color': '#8c2f1b',
            width: 4,
          },
        },
      ],
    })
    cyRef.current = cy

    cy.on('tap', 'node', (event: EventObject) => {
      handlers.current.onNodeTap(event.target.id())
    })
    cy.on('tap', 'edge', (event: EventObject) => {
      handlers.current.onSelect('relationship', event.target.id())
    })
    cy.on('tap', (event: EventObject) => {
      if (event.target === cy) handlers.current.onSelect(null, null)
    })
    cy.on('dragfree', 'node', (event: EventObject) => {
      const position = event.target.position()
      handlers.current.onMove(event.target.id(), position.x, position.y)
    })

    const observer = new ResizeObserver(() => {
      cy.resize()
      cy.fit(undefined, 48)
    })
    observer.observe(hostRef.current)

    return () => {
      observer.disconnect()
      cy.destroy()
      cyRef.current = null
    }
  }, [])

  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    const positions = layeredPositions(network)
    const maxCapacity = Math.max(1, ...network.relationships.map((rel) => rel.capacity))
    cy.elements().remove()
    cy.add([
      ...network.entities.map((entity) => ({
        data: {
          id: entity.id,
          label: entity.name,
          color: TYPE_COLOR[entity.entity_type],
        },
        position: positions[entity.id],
      })),
      ...network.relationships.map((rel) => ({
        data: {
          id: rel.id,
          source: rel.source_id,
          target: rel.target_id,
          label: `${rel.capacity}u · ${rel.lead_time_days}d`,
          width: 1.5 + (rel.capacity / maxCapacity) * 4,
        },
      })),
    ])
    cy.resize()
    cy.fit(undefined, 48)
  }, [network])

  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.elements().removeClass('selected connect highlight offline unmet')
    if (selectedId) cy.getElementById(selectedId).addClass('selected')
    if (connectFrom) cy.getElementById(connectFrom).addClass('connect')
    for (const id of highlightIds) cy.getElementById(id).addClass('highlight')
    for (const id of offlineIds) cy.getElementById(id).addClass('offline')
    for (const id of unmetIds) cy.getElementById(id).addClass('unmet')
  }, [selectedId, connectFrom, highlightIds, offlineIds, unmetIds, network])

  return (
    <div className="canvas-shell">
      <div className="echelon-labels" aria-hidden="true">
        <span>Suppliers</span>
        <span>Manufacturers</span>
        <span>Distributors</span>
        <span>Customers</span>
      </div>
      <div ref={hostRef} className="canvas" role="img" aria-label="Supply network map" />
    </div>
  )
}
