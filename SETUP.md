# Frontend-Backend Connection Setup

This guide explains how to run the frontend and backend together.

## Architecture

- **Backend**: Node.js/Express API running on `http://localhost:3000`
  - Serves data from `backend/database.json`
  - Provides REST API endpoints for companies, ESG data, and analysis

- **Frontend**: React + TypeScript app running on `http://localhost:8080`
  - Uses Vite dev server with proxy to backend
  - Fetches data from backend API using React Query

## Quick Start

### 1. Start the Backend Server

```bash
cd backend
npm install
npm start
```

The backend will be available at `http://localhost:3000`

### 2. Start the Frontend (in a new terminal)

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:8080`

## How It Works

1. **Proxy Configuration**: The frontend's Vite config proxies all `/api` requests to `http://localhost:3000`

2. **API Service**: The frontend uses `src/services/api.ts` to communicate with the backend

3. **React Query Hooks**: Components use hooks from `src/hooks/useCompanies.ts` to fetch and cache data

4. **Data Transformation**: Backend data is transformed to match the frontend's expected format

## Available API Endpoints

- `GET /api/companies` - List all companies
- `GET /api/companies/:id/esg-data` - Get company ESG data
- `GET /api/companies/:id/analysis` - Get company analysis and recommendations
- `GET /api/companies/:id/esg-data?metric=scope_1` - Get specific metric data

## Testing the Connection

1. Make sure both servers are running
2. Open `http://localhost:8080` in your browser
3. Navigate to the dashboard or company rankings
4. Data should load from the backend

## Troubleshooting

- **CORS errors**: The backend has CORS enabled, but ensure both servers are running
- **Connection refused**: Make sure the backend is running on port 3000
- **Port conflicts**: If port 3000 or 8080 is in use, update the ports in:
  - Backend: `backend/server.js` (line 8)
  - Frontend: `frontend/vite.config.ts` (server.port)
  - Frontend: `frontend/vite.config.ts` (proxy.target)
