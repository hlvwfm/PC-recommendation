import React from 'react'
import ReactDOM from 'react-dom/client'
import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/500.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource/be-vietnam-pro/700.css'
import '@fontsource/be-vietnam-pro/800.css'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient,QueryClientProvider } from '@tanstack/react-query'
import { WorkspaceProvider } from './ui'
import App from './app'
import './styles.css'
import './design.css'
import './catalog.css'

const query=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:45000,refetchOnWindowFocus:false}}})
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><QueryClientProvider client={query}><BrowserRouter><WorkspaceProvider><App/></WorkspaceProvider></BrowserRouter></QueryClientProvider></React.StrictMode>)
