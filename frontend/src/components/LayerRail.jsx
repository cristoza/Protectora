import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { CheckCircle, WarningCircle } from '@phosphor-icons/react'
import { STEPS, STATUS_LABEL, getStatus } from '../data/layers.js'
import { SPRING } from '../lib/motion.js'

const BADGE = {
  done: <CheckCircle size={14} weight="fill" className="text-risk-low" aria-hidden="true" />,
  missing: <WarningCircle size={14} weight="fill" className="text-risk-mid" aria-hidden="true" />,
}

// Mapa permanente en forma de stepper: un círculo por paso unido por una línea que se llena
// hasta el paso actual. Desde md cada paso muestra su etapa ("Capa 1", "Inicio") y su título;
// en pantallas pequeñas solo quedan los círculos y debajo se lee el título del paso activo.
export default function LayerRail({ current, onSelect, state }) {
  const reduce = useReducedMotion()
  const spring = reduce ? { duration: 0 } : SPRING
  const active = STEPS[current]
  return (
    <nav aria-label="Capas de protección">
      <ol className="grid py-2" style={{ gridTemplateColumns: `repeat(${STEPS.length}, minmax(0, 1fr))` }}>
        {STEPS.map((s, i) => {
          const status = getStatus(s.id, state)
          const isActive = i === current
          const passed = i < current
          return (
            <li key={s.id} className="relative flex justify-center">
              {i < STEPS.length - 1 && (
                <span className="absolute left-1/2 top-[1.125rem] h-0.5 w-full bg-line" aria-hidden="true">
                  <motion.span
                    className="block h-full origin-left bg-accent"
                    initial={false}
                    animate={{ scaleX: passed ? 1 : 0 }}
                    transition={spring}
                  />
                </span>
              )}
              <button
                type="button"
                onClick={() => onSelect(i)}
                aria-current={isActive ? 'step' : undefined}
                className="group relative flex w-full flex-col items-center gap-1.5 rounded-ctl px-1 pb-1 pt-1 text-center"
              >
                <span className="relative flex h-7 w-7 items-center justify-center">
                  {isActive && (
                    <motion.span
                      layoutId="rail-active"
                      className="absolute -inset-1 rounded-full bg-gradient-to-r from-accent to-accent-2 shadow-[0_8px_20px_-8px_var(--accent)]"
                      transition={spring}
                      aria-hidden="true"
                    />
                  )}
                  <span
                    className={`num relative flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold transition-colors duration-300 ${
                      isActive
                        ? 'bg-transparent text-white'
                        : passed
                          ? 'bg-accent text-white'
                          : 'bg-white text-muted ring-1 ring-line group-hover:text-ink group-hover:ring-accent/50'
                    }`}
                  >
                    {s.layer ?? s.badge}
                  </span>
                  {status && BADGE[status] && (
                    <AnimatePresence mode="popLayout" initial={false}>
                      <motion.span
                        key={status}
                        initial={reduce ? false : { scale: 0.3, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        exit={reduce ? undefined : { scale: 0.3, opacity: 0 }}
                        transition={{ type: 'spring', stiffness: 500, damping: 18 }}
                        className="absolute -right-2 -top-1.5 flex rounded-full bg-white"
                      >
                        {BADGE[status]}
                      </motion.span>
                    </AnimatePresence>
                  )}
                </span>
                <span className="sr-only md:not-sr-only md:flex md:flex-col md:items-center">
                  <span className={`text-[0.6875rem] font-medium uppercase tracking-wide ${isActive ? 'text-accent' : 'text-muted'}`}>
                    {s.layer ? `Capa ${s.layer}` : s.kicker}
                  </span>
                  <span
                    className={`mt-0.5 max-w-[11rem] text-xs leading-tight transition-colors ${
                      isActive ? 'font-semibold text-ink' : 'text-ink/70 group-hover:text-ink'
                    }`}
                  >
                    {s.title}
                  </span>
                </span>
                {status && <span className="sr-only">{STATUS_LABEL[status]}</span>}
              </button>
            </li>
          )
        })}
      </ol>
      <p className="pb-1 text-center text-sm md:hidden" aria-hidden="true">
        <span className="text-muted">{active.layer ? `Capa ${active.layer}` : active.kicker} · </span>
        <span className="font-semibold">{active.title}</span>
      </p>
    </nav>
  )
}
