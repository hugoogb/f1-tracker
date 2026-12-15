import { notFound } from 'next/navigation'
import { findNationalityBySlug } from '@/lib/seo-landing'

export default async function NationalityLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ slug: string }>
}) {
  const { slug } = await params
  if (!findNationalityBySlug(slug)) notFound()
  return children
}
