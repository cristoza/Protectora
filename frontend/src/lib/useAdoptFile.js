import { useState } from 'react'

// Una herramienta adopta la imagen que ya subió otra: cuando `file` cambia, llama a `adopt(file)` una vez,
// durante el render, para no encadenar un render extra desde un efecto.
export default function useAdoptFile(file, adopt) {
  const [seen, setSeen] = useState(null)
  if (file !== seen) {
    setSeen(file)
    if (file) adopt(file)
  }
}
