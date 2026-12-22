// WHAT: the entry point. Puts the App on the page inside the <div id="root"> of index.html.
import { StrictMode } from 'react' // Extra checks while developing.
import { createRoot } from 'react-dom/client' // Connects React to the page.
import './index.css' // Tailwind and our colours.
import App from './App' // The whole site.

if (location.pathname !== '/') history.replaceState(null, '', `/${location.hash || `#${location.pathname}`}`) // Pages live after the "#": /season becomes /#/season, and an unknown path gets the 404 page.

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>) // Draw it.
