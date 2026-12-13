import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import './styles.css'
import Layout from './components/Layout'
import Home from './pages/Home'
import Tone from './pages/Tone'
import Wallet from './pages/Wallet'
import Forecasts from './pages/Forecasts'
import Method from './pages/Method'

function NotFound() {
  return <p className="py-16">This page does not exist. Use the menu above to pick a section.</p>
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="tone" element={<Tone />} />
          <Route path="wallet" element={<Wallet />} />
          <Route path="forecasts" element={<Forecasts />} />
          <Route path="method" element={<Method />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
