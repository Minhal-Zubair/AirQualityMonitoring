import {
  Activity, AlertTriangle, ArrowLeftRight, BarChart3, Clock3, Database,
  Download, FileText, Gauge, Info, Layers3, MapPin, RefreshCw, Zap,
} from 'lucide-react'

type Props = { label: string; value: string; detail: string; icon: string }

const iconMap: Record<string, typeof Activity> = {
  '⌖': MapPin, '◷': Clock3, '◈': Layers3, '◎': MapPin,
  '▤': FileText, '↔': ArrowLeftRight, '⇩': Download, '⌁': Activity,
  '—': Info, '▦': Database, 'ϟ': Zap, '!': AlertTriangle,
  '▲': AlertTriangle, '≡': BarChart3, 'i': Info, '↻': RefreshCw,
}

export default function MetricCard({ label, value, detail, icon }: Props) {
  const Icon = iconMap[icon] || Gauge
  return (
    <article className="metric-card">
      <div className="metric-top">
        <span>{label}</span>
        <span className="metric-icon" aria-hidden="true"><Icon size={17} strokeWidth={2.1} /></span>
      </div>
      <strong className="metric-value">{value}</strong>
      <span className="metric-detail">{detail}</span>
    </article>
  )
}
