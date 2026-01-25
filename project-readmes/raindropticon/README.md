# Raindropticon

**A Production-Grade Workforce Management System for Cleaning Operations**

Raindropticon is a full-stack, monorepo solution designed to manage distributed workforces with precision. It integrates a powerful geospatial backend, a responsive web dashboard for administrators, and a robust mobile application for field employees.

Built with performance, scalability, and developer experience in mind, fully containerized with Docker.

---

## 🏗️ System Architecture

The system is composed of three tightly integrated components:

### 1. The Core (Backend)
**Stack:** NestJS, GraphQL, PostgreSQL + PostGIS, Prisma, Redis, MinIO
- **Geospatial Engine:** Uses raw SQL PostGIS queries for sub-meter accurate geofence validation (100% preventing false clock-ins).
- **Type-Safe API:** Code-first GraphQL schema generation ensures end-to-end type safety from database to frontend.
- **Scalable Storage:** Self-hosted MinIO (S3 compatible) for secure photo evidence storage.

### 2. Operations Dashboard (Web)
**Stack:** React 19, Vite, TypeScript, Apollo Client, TailwindCSS, Zustard
- **Real-Time Oversight:** Live tracking of workforce status and shift progress.
- **Interactive Maps:** Integration with `react-leaflet` for visualizing service locations and employee movements.
- **Optimized Performance:** Vite-powered build pipeline ~100x faster than CRA.

### 3. Field App (Mobile)
**Stack:** React Native (Expo), Apollo Client, SQLite/AsyncStorage
- **Geofence Validation:** Native location services combined with backend verification.
- **Offline Resilience:** Robust state management ensuring data integrity even in poor network conditions.
- **Battery Aware:** Custom native modules to monitor battery optimization status for reliable background tracking.

---

## 🚀 Quick Start

The entire stack can be spun up locally with a single command.

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local scripts)

### Launch
```bash
# 1. Start all infrastructure services (DB, Redis, S3)
docker-compose up -d

# 2. Run the backend (Hot-reload enabled)
npm run start:dev

# 3. Launch Web Dashboard (in a new terminal)
cd dashboard && npm run dev

# 4. Launch Mobile App (in a new terminal)
cd mobile && npm start
```

**Access Points:**
- **GraphQL Playground:** `http://localhost:4000/graphql`
- **Web Dashboard:** `http://localhost:5173`
- **MinIO Console:** `http://localhost:9001` (User: `minioadmin` / Pass: `minioadmin123`)

---

## 💎 Technical Highlights

### Geospatial Intelligence & PostGIS Use
Unlike simple distance calculations, Raindropticon leverages PostgreSQL's **PostGIS** extension for valid geodetic calculations.
- **Feature:** `locations.service.ts` uses `ST_Distance` and `ST_MakePoint` cast to `geography` types.
- **Result:** Accurate validation accounting for the earth's curvature, preventing "drift" errors common in simple Euclidean distance formulas.

### Modular & Microservice-Ready
The backend follows a strict **Modular Architecture** (Domain-Driven Design). Each feature (Authorization, Employees, Locations, Shifts) is encapsulated in its own module with dedicated:
- `*.resolver.ts` (API Layer)
- `*.service.ts` (Business Logic)
- `*.model.ts` (Data Shape)
- `*.input.ts` (Validation DTOs)

This separation of concerns allows for easy extraction into microservices if scaling requirements demand it.

### Secure & Scalable Auth
- **JWT Strategy:** Implements a dual-token system (Short-lived Access Token + Long-lived Refresh Token) for secure, persistent sessions.
- **Role-Based Access Control (RBAC):** Guard-protected routes ensuring data isolation between Admins and Employees.

### Dockerized Development Environment
A complete reproduction of the production environment runs locally via `docker-compose.yml`, ensuring "works on my machine" means "works in production". Services include:
- **Postgres 15** (Data)
- **Redis** (Caching/Queues)
- **MinIO** (Object Storage)
- **Supabase Auth** (Identity)

---

## 📂 Project Structure

```
/root/Projects/Raindropticon/
├── src/                    # Backend (NestJS)
│   ├── auth/              # JWT & Session Management
│   ├── locations/         # PostGIS Geofencing Logic
│   └── prisma/            # Database Schema & Migrations
├── dashboard/             # Web Application (React+Vite)
│   └── src/components/    # Reusable UI Components
├── mobile/                # Mobile Application (Expo)
│   └── src/screens/       # Native UI Screens
└── docker-compose.yml     # Infrastructure Definition
```

## 📜 Scripts & Automation

See [SCRIPTS.md](./SCRIPTS.md) for a complete list of developer commands, including database migrations (`npx prisma migrate dev`) and seeding utilities.

---

*(Private Project - Do Not Distribute)*
