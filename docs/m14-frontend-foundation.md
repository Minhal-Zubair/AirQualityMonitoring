# M14 — React Frontend Foundation

## Objective
Establish the frontend application structure and reusable visual foundation before implementing data-heavy dashboard pages in subsequent modules.

## Architecture
- Vite development/build tooling
- React 18 function components
- TypeScript strict mode
- `src/layouts/` for application layout
- `src/components/` for reusable UI elements
- `src/pages/` for route/page-level screens
- `src/styles/` for global tokens and responsive styling

## Current UI state
The Overview page is a structural preview only. Metric values use em dashes. The map is a placeholder. API and WebSocket status are explicitly marked not checked. No sample or modelled readings are presented as live data.

## Later integration
- M15 onward: expand the component system and dashboard pages according to the module roadmap.
- REST API integration must use the existing M12 endpoints.
- Live updates must use the M13 WebSocket endpoint.
- Do not claim API/WebSocket connectivity until an actual runtime check succeeds.
