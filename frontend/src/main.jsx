import '@fontsource-variable/inter'
import '@fontsource-variable/space-grotesk'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'
import { applyTheme, savedTheme } from './theme.js'

applyTheme(savedTheme()) // before the first paint, so the page does not flash
createRoot(document.getElementById('root')).render(<App />)
