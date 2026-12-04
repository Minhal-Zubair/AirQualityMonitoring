# AirPulse Pakistan — Module 14

## Scope
M14 introduces the React + TypeScript + Vite frontend foundation and a responsive dashboard shell/design-system starter. It is intentionally a UI foundation, not the complete dashboard integration.

### Included
- React 18 + TypeScript + Vite setup
- Responsive sidebar/topbar application layout
- Reusable brand, status pill, and metric card components
- Overview page scaffold with clearly marked placeholders
- Shared CSS tokens and responsive styles
- No fabricated air-quality measurements and no fake API connectivity

### Requirements
- Node.js 20.19+ or 22.12+
- npm 10+

### Run
From the repository root:

```bash
cd frontend
npm install
npm run typecheck
npm run build
npm run dev
```

Open `http://localhost:5173`.

## Important integration note
This module adds a new `frontend/` directory. It does not modify the existing `backend/` directory. The dashboard intentionally shows dashes and connection states as unknown/not checked until later modules integrate the M12 REST API and M13 WebSocket stream.

## Verification
Run `npm run typecheck` and `npm run build` after installing dependencies. This package has not been tested inside the user's local Windows/WSL environment.
