import React, { useEffect, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import { mount } from './src/console.js'
import { client } from './src/client.js'

export function QualityConsole({ api = client }) {
  const container = useRef(null)
  // React owns the boundary. Both launch modes use the same dashboard and lifecycle.
  useEffect(() => mount(container.current, api), [api])
  return React.createElement('div', { ref: container })
}

createRoot(document.getElementById('root')).render(React.createElement(QualityConsole))
