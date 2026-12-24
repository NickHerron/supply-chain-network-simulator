import type { Entity, EntityType, Network } from './types'

const COLUMN_X: Record<EntityType, number> = {
  supplier: 110,
  manufacturer: 320,
  distributor: 530,
  customer: 740,
}

export function layeredPositions(network: Network): Record<string, { x: number; y: number }> {
  const grouped: Record<EntityType, Entity[]> = {
    supplier: [],
    manufacturer: [],
    distributor: [],
    customer: [],
  }
  for (const entity of network.entities) {
    grouped[entity.entity_type].push(entity)
  }
  const positions: Record<string, { x: number; y: number }> = {}
  for (const type of Object.keys(grouped) as EntityType[]) {
    const column = grouped[type]
    column.forEach((entity, index) => {
      const stored = entity.x != null && entity.y != null
      positions[entity.id] = stored
        ? { x: entity.x as number, y: entity.y as number }
        : {
            x: COLUMN_X[type],
            y: 90 + index * 110,
          }
    })
  }
  return positions
}

export function resetLayeredPositions(network: Network): Record<string, { x: number; y: number }> {
  const grouped: Record<EntityType, Entity[]> = {
    supplier: [],
    manufacturer: [],
    distributor: [],
    customer: [],
  }
  for (const entity of network.entities) {
    grouped[entity.entity_type].push(entity)
  }
  const positions: Record<string, { x: number; y: number }> = {}
  for (const type of Object.keys(grouped) as EntityType[]) {
    grouped[type].forEach((entity, index) => {
      positions[entity.id] = {
        x: COLUMN_X[type],
        y: 90 + index * 110,
      }
    })
  }
  return positions
}
