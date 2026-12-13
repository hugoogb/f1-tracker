interface PointLabelProps {
  x?: number | string
  y?: number | string
  index?: number
}

export type EndLabelPlacement = 'above' | 'below'

const OFFSET: Record<EndLabelPlacement, number> = { above: -4, below: 12 }

export function endLabel(
  text: string,
  color: string,
  lastIndex: number,
  placement: EndLabelPlacement = 'above',
) {
  return function EndLabel({ x, y, index }: PointLabelProps) {
    if (index !== lastIndex || x === undefined || y === undefined) return <g />
    return (
      <text
        x={Number(x) + 8}
        y={Number(y)}
        dy={OFFSET[placement]}
        fill={color}
        fontSize={12}
        fontWeight={600}
      >
        {text}
      </text>
    )
  }
}

export function endLabelMargin(...texts: string[]): number {
  return Math.max(20, ...texts.map((t) => t.length * 7 + 16))
}

export function lastIndexWhere<T>(items: readonly T[], has: (item: T) => boolean): number {
  for (let i = items.length - 1; i >= 0; i--) if (has(items[i])) return i
  return -1
}
