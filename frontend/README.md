# Loan Africa web app

React 18 single-page app (Create React App) for Loan Africa, with React Router, axios and Recharts. It talks to the Flask API in `../backend` (port 5000).

```bash
npm install
npm start        # development server on http://localhost:3000
npm test
npm run build    # production build (used by ../deploy/build_dist.py)
```

`src/pages/` holds the screens (Dashboard, Customers, Loans, Loan products, Payments, Credit scoring, AI Lab, Risk centre, Accounting, Analytics, Reports, Staff and admin, Track). `src/api.js` is the API client, and `src/auth/AuthContext.js` holds the session. `.env.production` sets the production API location.

Usually started with the rest of the system by `..\start.bat`. See [../README.md](../README.md).
