import { api, notFoundIfMissing } from '@/lib/api'

export default async function ConstructorLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ ref: string }>
}) {
  const { ref } = await params
  await notFoundIfMissing(api.constructors.get(ref))
  return children
}
