import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { GenerationProvider } from './contexts/GenerationContext'
import App from './App'
import './index.css'

const Root = (
  <BrowserRouter>
    <GenerationProvider>
      <App />
      <Toaster 
        position="top-right"
        toastOptions={{
          style: {
            background: '#1a1a25',
            color: '#fff',
            border: '1px solid #32323f',
          },
        }}
      />
    </GenerationProvider>
  </BrowserRouter>
);

const isProd = (import.meta as any).env?.PROD;
ReactDOM.createRoot(document.getElementById('root')!).render(
  isProd ? <React.StrictMode>{Root}</React.StrictMode> : Root
)
