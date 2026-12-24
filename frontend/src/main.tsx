import { StrictMode } from 'react'
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import Landing from './Landing'

function Site() {
  const [workspace, setWorkspace] = useState(window.location.hash === '#workspace')
  useEffect(() => {
    const update = () => setWorkspace(window.location.hash === '#workspace')
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return workspace ? <App /> : <Landing />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Site />
  </StrictMode>,
)
