import { api, notFoundIfMissing } from '@/lib/api'

export default async function CircuitLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ ref: string }>
}) {
  const { ref } = await params
  await notFoundIfMissing(api.circuits.get(ref))
  return children
}
