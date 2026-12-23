import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'
import './support.css'
import './refresh.css'
import './wow.css'
import './studio.css'
import './voice.css'
import './features.css'
import './classes.css'
import './city.css'
import './motion.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
