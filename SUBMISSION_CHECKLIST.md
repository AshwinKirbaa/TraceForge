# TraceForge Hackathon Submission Checklist

- [x] **GitHub Repository**: `https://github.com/AshwinKirbaa/TraceForge`
- [x] **Backend Core & APIs**: FastAPI, DuckDB/Parquet, Polars, NetworkX, SciPy
- [x] **Automated Tests**: 14/14 passing (`pytest -v`)
- [x] **Adversarial Benchmarks**: 55 scenarios, 100% Top-1 accuracy, 0% false attribution (`benchmarks/report.md`)
- [x] **E2E Smoke Test**: 18-step workflow verified (`scripts/smoke_test.py`)
- [x] **Frontend Handoff**: `FRONTEND_API_GUIDE.md` with TypeScript contracts & Vite proxy
- [x] **Docker Image Build**: `traceforge-backend:latest` built (`1.21GB`)
- [ ] **Docker Container Run**: Blocked by host Docker Desktop VM error (`read-only file system` on containerd `metadata.db`; restart Docker Desktop and re-run `docker run`)
- [ ] **Cloud Deployment**: Deploy container to Render/Railway with persistent `/app/data` volume
- [ ] **Frontend Integration**: Connect teammate's frontend to `VITE_API_BASE_URL`
- [ ] **7-Slide Presentation**: Finalize hackathon pitch deck
- [ ] **Live Demo Rehearsal**: Run `DEMO_GUIDE.md` (`furnace_overheating`, seed `42`, batch `B0000`)
