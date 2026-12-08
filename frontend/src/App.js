import React, { useState } from 'react';
import { BrowserRouter as Router, Routes, Route, NavLink, useLocation } from 'react-router-dom';
import {
  FiGrid, FiUsers, FiCreditCard, FiDollarSign, FiPackage, FiCpu, FiShield, FiSliders, FiBarChart2,
  FiFileText, FiBook, FiSettings, FiLogOut, FiLock, FiSidebar, FiExternalLink
} from 'react-icons/fi';
import Dashboard from './pages/Dashboard';
import Customers from './pages/Customers';
import Loans from './pages/Loans';
import Payments from './pages/Payments';
import Analytics from './pages/Analytics';
import AdminPanel from './pages/AdminPanel';
import StaffAdmin from './pages/StaffAdmin';
import LoanProducts from './pages/LoanProducts';
import Accounting from './pages/Accounting';
import Reports from './pages/Reports';
import CreditScoring from './pages/CreditScoring';
import AILab from './pages/AILab';
import RiskCenter from './pages/RiskCenter';
import Track from './pages/Track';
import Login, { ChangePassword } from './pages/Login';
import { AuthProvider, useAuth } from './auth/AuthContext';
import Logo from './components/Logo';
import './styles/App.css';
import './styles/Auth.css';
import './styles/Brand.css';
import './styles/ai.css';

const PAGE_NAMES = {
  '/': 'Overview', '/dashboard': 'Overview', '/customers': 'Customers', '/loans': 'Loans', '/payments': 'Payments',
  '/products': 'Loan products', '/ai-lab': 'AI Credit Lab', '/risk': 'Risk & Fairness', '/credit-scoring': 'Policy scorecard',
  '/analytics': 'Analytics', '/reports': 'Reports', '/accounting': 'Accounting', '/admin': 'Administration', '/admin/system': 'System'
};

function NoAccess() {
  return <div className="sw-empty"><h4>No access</h4>You do not have permission to open this page.</div>;
}

function NavItem({ to, icon: Icon, label, end }) {
  return (
    <NavLink to={to} end={end} className={({ isActive }) => `sw-nav-link ${isActive ? 'active' : ''}`} title={label}>
      <Icon size={18} />
      <span className="sw-nav-label">{label}</span>
    </NavLink>
  );
}

function Crumb() {
  const { pathname } = useLocation();
  return (
    <div className="sw-crumb">
      <span>Loan Africa</span>
      <span aria-hidden="true">/</span>
      <strong>{PAGE_NAMES[pathname] || 'Loan Africa'}</strong>
    </div>
  );
}

// Re-mounts on navigation so each page eases in
function Content({ children }) {
  const { pathname } = useLocation();
  return <div className="sw-content" key={pathname}>{children}</div>;
}

function AppShell() {
  const { user, checking, logout, can } = useAuth();
  const [open, setOpen] = useState(() => window.innerWidth > 900);
  const [showChangePassword, setShowChangePassword] = useState(false);

  if (checking) {
    return <div className="sw-row" style={{ justifyContent: 'center', minHeight: '100vh' }}><div className="sw-spinner" /></div>;
  }
  if (!user) return <Login />;
  if (user.must_change_password) return <ChangePassword forced />;

  const isAdmin = can('users.manage');
  const showAccounting = user.sees_all_branches || ['Administrator', 'Operations Manager', 'Finance Officer'].includes(user.role);
  const initials = user.full_name.split(' ').map(p => p[0]).slice(0, 2).join('').toUpperCase();

  return (
    <div className="sw-app">
      <aside className={`sw-sidebar ${open ? '' : 'closed'}`}>
        <div className="sw-brand">
          <Logo size={30} />
          <span className="sw-brand-name">Loan Africa</span>
        </div>

        <nav className="sw-nav">
          <div className="sw-nav-group">
            <NavItem to="/dashboard" icon={FiGrid} label="Overview" />
          </div>
          <div className="sw-nav-group">
            <p className="sw-nav-group-title">Lending</p>
            <NavItem to="/customers" icon={FiUsers} label="Customers" />
            <NavItem to="/loans" icon={FiCreditCard} label="Loans" />
            <NavItem to="/payments" icon={FiDollarSign} label="Payments" />
            <NavItem to="/products" icon={FiPackage} label="Loan products" />
          </div>
          <div className="sw-nav-group">
            <p className="sw-nav-group-title">AI &amp; Risk</p>
            <NavItem to="/ai-lab" icon={FiCpu} label="AI Credit Lab" />
            <NavItem to="/risk" icon={FiShield} label="Risk & Fairness" />
            <NavItem to="/credit-scoring" icon={FiSliders} label="Policy scorecard" />
          </div>
          <div className="sw-nav-group">
            <p className="sw-nav-group-title">Insights</p>
            <NavItem to="/analytics" icon={FiBarChart2} label="Analytics" />
            <NavItem to="/reports" icon={FiFileText} label="Reports" />
            {showAccounting && <NavItem to="/accounting" icon={FiBook} label="Accounting" />}
          </div>
          {isAdmin && (
            <div className="sw-nav-group">
              <p className="sw-nav-group-title">Admin</p>
              <NavItem to="/admin" icon={FiSettings} label="Staff & settings" end />
            </div>
          )}
          <div className="sw-nav-group">
            <a className="sw-nav-link" href="/track" target="_blank" rel="noreferrer" title="Borrower portal">
              <FiExternalLink size={18} />
              <span className="sw-nav-label">Borrower portal</span>
            </a>
          </div>
        </nav>

        <div className="sw-sidebar-foot">
          <div className="sw-user">
            <div className="sw-avatar">{initials}</div>
            <div className="sw-user-meta">
              <div className="sw-user-name">{user.full_name}</div>
              <div className="sw-user-role">{user.role}{user.branch ? ` · ${user.branch}` : ''}</div>
            </div>
          </div>
          <button onClick={() => setShowChangePassword(true)} className="sw-foot-btn" title="Change password">
            <FiLock size={16} /><span className="sw-foot-label">Change password</span>
          </button>
          <button onClick={() => window.confirm('Log out of Loan Africa?') && logout()} className="sw-foot-btn" title="Log out">
            <FiLogOut size={16} /><span className="sw-foot-label">Log out</span>
          </button>
        </div>
      </aside>

      <main className="sw-main">
        <header className="sw-topbar">
          <button className="sw-icon-btn" onClick={() => setOpen(!open)} aria-label="Toggle navigation">
            <FiSidebar size={18} />
          </button>
          <Crumb />
          <div className="sw-topbar-right">
            <span className="sw-live"><span className="sw-live-dot" />Live</span>
          </div>
        </header>

        <Content>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/customers" element={<Customers />} />
            <Route path="/loans" element={<Loans />} />
            <Route path="/payments" element={<Payments />} />
            <Route path="/products" element={<LoanProducts />} />
            <Route path="/ai-lab" element={<AILab />} />
            <Route path="/risk" element={<RiskCenter />} />
            <Route path="/credit-scoring" element={<CreditScoring />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/accounting" element={showAccounting ? <Accounting /> : <NoAccess />} />
            <Route path="/admin" element={isAdmin ? <StaffAdmin /> : <NoAccess />} />
            <Route path="/admin/system" element={isAdmin ? <AdminPanel /> : <NoAccess />} />
            <Route path="*" element={<Dashboard />} />
          </Routes>
        </Content>
      </main>

      {showChangePassword && <ChangePassword onClose={() => setShowChangePassword(false)} />}
    </div>
  );
}

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/track" element={<Track />} />
        <Route path="*" element={<AuthProvider><AppShell /></AuthProvider>} />
      </Routes>
    </Router>
  );
}

export default App;
