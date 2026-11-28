const KEY = 'ev_progress'

// Recorrido de Aprendizaje sin cuenta: vive solo en sessionStorage (esta pestaña, hasta cerrarla), nunca en el
// servidor. Sin archivo de imagen, como el progreso de la cuenta: solo ajustes, marcas y la última auditoría.
export function loadLocalProgress() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? {}
  } catch {
    return {}
  }
}

export function saveLocalProgress(state) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(state))
  } catch { /* almacenamiento bloqueado o lleno: el recorrido sigue solo en memoria */ }
}

const UNLOCK_KEY = 'ev_lab_unlocked'

// El Laboratorio se abre al llegar al resumen del recorrido; la marca vive solo en esta pestaña.
export function loadLabUnlocked() {
  try {
    return sessionStorage.getItem(UNLOCK_KEY) === '1'
  } catch {
    return false
  }
}

export function saveLabUnlocked() {
  try {
    sessionStorage.setItem(UNLOCK_KEY, '1')
  } catch { /* sin almacenamiento: queda desbloqueado solo en memoria */ }
}
