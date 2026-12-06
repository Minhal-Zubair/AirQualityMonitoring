import type { ApiRecord } from '../api/client'

export type CityAverage = {
  city: string
  pollutant: string
  unit: string
  dataType: string
  provider: string
  average: number
  observations: number
  groupKey: string
  groupLabel: string
  chartLabel: string
  key: string
}

function text(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function numericValue(value: unknown): number | null {
  if (typeof value !== 'number' && typeof value !== 'string') return null
  if (typeof value === 'string' && !value.trim()) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

export function aggregateCityAverages(records: ApiRecord[]): CityAverage[] {
  const groups = new Map<string, {
    city: string
    pollutant: string
    unit: string
    dataType: string
    provider: string
    total: number
    observations: number
    groupKey: string
    groupLabel: string
    chartLabel: string
    key: string
  }>()

  records.forEach((record) => {
    const city = text(record.city, '')
    const pollutant = text(record.pollutant, '')
    const value = numericValue(record.value)
    if (!city || !pollutant || value === null) return

    const unit = text(record.unit, 'unit not provided')
    const dataType = text(record.data_type, 'unknown').toUpperCase()
    const provider = text(record.provider, 'unknown')
    const groupKey = JSON.stringify([pollutant.toUpperCase(), unit, dataType, provider])
    const key = JSON.stringify([groupKey, city])
    const group = groups.get(key)
    if (group) {
      group.total += value
      group.observations += 1
      return
    }

    groups.set(key, {
      city,
      pollutant,
      unit,
      dataType,
      provider,
      total: value,
      observations: 1,
      groupKey,
      groupLabel: `${pollutant.toUpperCase()} · ${dataType} · ${provider} · ${unit}`,
      chartLabel: `${city} · ${dataType === 'MODELLED' ? 'model' : dataType === 'GROUND_SENSOR' ? 'sensor' : 'other'}`,
      key,
    })
  })

  return [...groups.values()]
    .map(({ total, ...group }) => ({
      ...group,
      average: total / group.observations,
    }))
    .sort((a, b) => a.groupLabel.localeCompare(b.groupLabel) || b.average - a.average)
}
