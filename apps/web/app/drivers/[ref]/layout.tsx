import { api, notFoundIfMissing } from '@/lib/api'

export default async function DriverLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ ref: string }>
}) {
  const { ref } = await params
  await notFoundIfMissing(api.drivers.get(ref))
  return children
}
