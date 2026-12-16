import { notFound } from 'next/navigation'
import { findConstructorNationalityBySlug } from '@/lib/seo-landing'

export default async function ConstructorNationalityLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ slug: string }>
}) {
  const { slug } = await params
  if (!findConstructorNationalityBySlug(slug)) notFound()
  return children
}
