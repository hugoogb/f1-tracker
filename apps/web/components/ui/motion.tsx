'use client'

import {
  motion,
  useMotionValue,
  useTransform,
  animate,
  useInView,
  useReducedMotion,
} from 'motion/react'
import { useEffect, useRef, type ReactNode } from 'react'
import React from 'react'

import { cn } from '@/lib/utils'

interface FadeInProps {
  children: ReactNode
  delay?: number
  className?: string
  y?: number
}

export function FadeIn({ children, delay = 0, className, y = 8 }: FadeInProps) {
  const shouldReduce = useReducedMotion()

  return (
    <motion.div
      initial={{ opacity: 0, y }}
      animate={{ opacity: 1, y: 0 }}
      transition={shouldReduce ? { duration: 0 } : { duration: 0.3, delay, ease: 'easeOut' }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

interface StaggerListProps {
  children: ReactNode
  className?: string
  staggerDelay?: number
}

export function StaggerList({ children, className, staggerDelay = 0.03 }: StaggerListProps) {
  const shouldReduce = useReducedMotion()

  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: {
          transition: { staggerChildren: shouldReduce ? 0 : staggerDelay },
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

interface StaggerItemProps {
  children: ReactNode
  className?: string
}

export function StaggerItem({ children, className }: StaggerItemProps) {
  const shouldReduce = useReducedMotion()

  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 8 },
        visible: {
          opacity: 1,
          y: 0,
          transition: shouldReduce ? { duration: 0 } : { duration: 0.3, ease: 'easeOut' },
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

interface AnimatedNumberProps {
  value: number
  className?: string
}

export function AnimatedNumber({ value, className }: AnimatedNumberProps) {
  const ref = useRef<HTMLSpanElement>(null)
  const shouldReduce = useReducedMotion()
  const inView = useInView(ref, { once: true })
  const count = useMotionValue(0)
  const display = useTransform(count, (v) => Math.round(v).toLocaleString())

  useEffect(() => {
    if (!inView) return
    if (shouldReduce) {
      count.set(value)
      return
    }
    const controls = animate(count, value, {
      duration: 1.2,
      ease: 'easeOut',
    })
    return controls.stop
  }, [inView, count, value, shouldReduce])

  return (
    <motion.span ref={ref} className={className}>
      {display}
    </motion.span>
  )
}

interface MotionCardProps {
  children: ReactNode
  className?: string
}

export function MotionCard({ children, className }: MotionCardProps) {
  return (
    <div
      className={cn(
        'transition-transform duration-150 ease-out active:scale-[0.99] motion-reduce:active:scale-100',
        className,
      )}
    >
      {children}
    </div>
  )
}

interface PodiumRevealProps {
  children: ReactNode[]
  className?: string
}

export function PodiumReveal({ children, className }: PodiumRevealProps) {
  const shouldReduce = useReducedMotion()
  const delayOrder = [2, 1, 0]

  return (
    <div className={cn('grid grid-cols-3 gap-3', className)}>
      {React.Children.map(children, (child, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={
            shouldReduce
              ? { duration: 0 }
              : {
                  duration: 0.3,
                  delay: delayOrder.indexOf(i) * 0.08,
                  ease: 'easeOut',
                }
          }
        >
          {child}
        </motion.div>
      ))}
    </div>
  )
}
