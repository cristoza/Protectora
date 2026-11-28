// Piezas de presentación compartidas por la evaluación SUS (EvaluationFlow) y las pruebas de
// conocimientos (KnowledgeTest), para que ambas encuestas se vean y se recorran igual.

// Progreso por etapas: una barra por etapa con su nombre debajo. `current` igual a
// labels.length marca todas como completas (pantalla de gracias o de resultados).
export function SurveySteps({ labels, current }) {
  return (
    <ol className="mt-5 grid gap-2" style={{ gridTemplateColumns: `repeat(${labels.length}, minmax(0, 1fr))` }}>
      {labels.map((label, i) => (
        <li key={label} aria-current={i === current ? 'step' : undefined}>
          <span className={`block h-1.5 rounded-full transition-colors ${i <= current ? 'bg-accent' : 'bg-line'}`} aria-hidden="true" />
          <span className={`mt-1.5 block text-xs ${i === current ? 'font-semibold text-ink' : 'text-muted'}`}>
            <span className="num">{i + 1}.</span> {label}
          </span>
        </li>
      ))}
    </ol>
  )
}

// Pregunta numerada dentro de una tarjeta. Las opciones quedan alineadas con el texto del enunciado.
export function SurveyQuestion({ index, legend, children, className = '' }) {
  return (
    <li className={`card p-5 sm:p-6 ${className}`}>
      <fieldset>
        <legend className="w-full">
          <span className="flex items-start gap-3">
            <span className="num flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-raised text-xs font-semibold text-muted">
              {index}
            </span>
            <span className="pt-0.5 font-medium leading-snug">{legend}</span>
          </span>
        </legend>
        <div className="mt-4 sm:pl-10">{children}</div>
      </fieldset>
    </li>
  )
}

// Escala tipo Likert: en escritorio cinco mosaicos iguales con el número arriba y la etiqueta
// debajo; en móvil una lista vertical con número y etiqueta en la misma fila.
export function LikertScale({ name, scale, value, onChange }) {
  return (
    <div className="grid gap-2 sm:grid-cols-5">
      {scale.map((s) => {
        const checked = value === s.value
        return (
          <label
            key={s.value}
            className={`flex cursor-pointer items-center gap-3 rounded-ctl border px-3 py-2.5 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent sm:flex-col sm:justify-start sm:gap-2 sm:px-2 sm:py-3 sm:text-center ${
              checked ? 'border-accent bg-accent/5' : 'border-line bg-white hover:border-accent/50'
            }`}
          >
            <input type="radio" name={name} value={s.value} checked={checked} onChange={() => onChange(s.value)} className="sr-only" />
            <span
              className={`num flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold transition-colors ${
                checked ? 'bg-accent text-accent-ink' : 'bg-raised text-ink'
              }`}
            >
              {s.value}
            </span>
            <span className={`text-sm leading-tight sm:text-xs ${checked ? 'font-medium text-ink' : 'text-muted'}`}>{s.label}</span>
          </label>
        )
      })}
    </div>
  )
}

// Barra de acciones fija al pie mientras se responde: cuántas preguntas faltan y los botones.
export function SurveyActions({ answered, total, children }) {
  return (
    <div className="sticky bottom-4 z-30 mt-8 flex flex-wrap items-center justify-between gap-3 rounded-box border border-line bg-white/90 p-3 pl-5 shadow-lg backdrop-blur-xl">
      {total ? (
        <div className="min-w-32 flex-1" aria-live="polite">
          <p className="num text-sm">
            <span className="font-semibold">{answered}</span> <span className="text-muted">de {total} respondidas</span>
          </p>
          <div className="mt-1.5 h-1 max-w-48 overflow-hidden rounded-full bg-raised" aria-hidden="true">
            <div className="h-full rounded-full bg-accent transition-[width] duration-300" style={{ width: `${(answered / total) * 100}%` }} />
          </div>
        </div>
      ) : <span />}
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  )
}
