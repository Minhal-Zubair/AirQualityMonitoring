import { Circle } from 'lucide-react'

type Props = { label: string; tone?: 'neutral' | 'good' | 'warning' }

export default function StatusPill({ label, tone = 'neutral' }: Props) {
  return <span className={`status-pill status-${tone}`}><Circle size={7} fill="currentColor" />{label}</span>
}
