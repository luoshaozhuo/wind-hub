import { ref } from 'vue'
import recipe from '../styles/theme.json'

const key = 'windhub.theme'
function initialTheme() {
  try {
    const saved = localStorage.getItem(key)
    if (saved === 'dark' || saved === 'light') return saved === 'dark'
  } catch {
    /* Storage may be unavailable. */
  }
  return Boolean(recipe.dark)
}
export const darkTheme = ref(initialTheme())
export function applyTheme() {
  document.documentElement.classList.toggle('dark', darkTheme.value)
  document.documentElement.style.colorScheme = darkTheme.value ? 'dark' : 'light'
}
export function toggleTheme() {
  darkTheme.value = !darkTheme.value
  applyTheme()
  try {
    localStorage.setItem(key, darkTheme.value ? 'dark' : 'light')
  } catch {
    /* Session only. */
  }
}
