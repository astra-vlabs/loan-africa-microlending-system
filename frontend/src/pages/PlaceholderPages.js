// Payments.js
import React, { useState, useEffect } from 'react';
import { FiSearch, FiPlus, FiCheckCircle, FiClock } from 'react-icons/fi';
import { paymentAPI } from '../api';
import '../styles/Payments.css';

export function Payments() {
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPayments();
  }, []);

  const fetchPayments = async () => {
    try {
      const response = await paymentAPI.listPayments();
      setPayments(response.data.payments || getMockPayments());
    } catch (error) {
      setPayments(getMockPayments());
    } finally {
      setLoading(false);
    }
  };

  const getMockPayments = () => [
    {
      payment_id: 'PAY-001',
      loan_id: 'LOAN-4BCF5122',
      customer_name: 'Tendai Mwangi',
      amount: 1650,
      method: 'ecocash',
      status: 'completed',
      date: '2026-09-24'
    },
    {
      payment_id: 'PAY-002',
      loan_id: 'LOAN-8F80FD40',
      customer_name: 'Blessing Ndlela',
      amount: 1800,
      method: 'bank_transfer',
      status: 'completed',
      date: '2026-09-23'
    }
  ];

  if (loading) return <div className="loading">Loading payments...</div>;

  return (
    <div className="payments">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Money</div>
          <h1 className="sw-title">Payment Processing</h1>
          <p className="sw-subtitle">Every repayment received, with its method and status.</p>
        </div>
        <div className="sw-head-actions">
          <button className="btn-primary">
            <FiPlus size={20} />
            Record Payment
          </button>
        </div>
      </div>

      <div className="payments-summary">
        <div className="summary-card">
          <p className="summary-label">Total Collected</p>
          <h3 className="summary-value">ZWL 3,450</h3>
          <span className="summary-subtext">2 payments</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Pending Approvals</p>
          <h3 className="summary-value">0</h3>
          <span className="summary-subtext">No pending</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Collection Rate</p>
          <h3 className="summary-value">100%</h3>
          <span className="summary-subtext">On-time</span>
        </div>
      </div>

      <div className="payments-table-container">
        <table className="payments-table">
          <thead>
            <tr>
              <th>Payment ID</th>
              <th>Customer</th>
              <th>Loan ID</th>
              <th className="num">Amount</th>
              <th>Method</th>
              <th>Status</th>
              <th>Date</th>
            </tr>
          </thead>
          <tbody>
            {payments.map(payment => (
              <tr key={payment.payment_id}>
                <td className="loan-id">{payment.payment_id}</td>
                <td className="customer-name">{payment.customer_name}</td>
                <td className="loan-id">{payment.loan_id}</td>
                <td className="amount">ZWL {payment.amount.toLocaleString()}</td>
                <td className="method">{payment.method}</td>
                <td>
                  <span className={`status-badge ${payment.status}`}>
                    {payment.status}
                  </span>
                </td>
                <td>{payment.date}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// Analytics.js
import React, { useState, useEffect } from 'react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { analyticsAPI } from '../api';
import '../styles/Analytics.css';

export function Analytics() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAnalytics();
  }, []);

  const fetchAnalytics = async () => {
    try {
      const response = await analyticsAPI.getDatabaseStats();
      setStats(response.data);
    } catch (error) {
      setStats(getMockStats());
    } finally {
      setLoading(false);
    }
  };

  const getMockStats = () => ({
    total_customers: 5,
    total_loans: 5,
    active_loans: 5,
    total_portfolio_value: 145000,
    par_30: 0,
    par_60: 0,
    par_90: 0
  });

  const chartData = [
    { month: 'Jan', revenue: 2000 },
    { month: 'Feb', revenue: 3000 },
    { month: 'Mar', revenue: 5000 },
    { month: 'Apr', revenue: 4500 }
  ];

  if (loading) return <div className="loading">Loading analytics...</div>;

  return (
    <div className="analytics">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Insights</div>
          <h1 className="sw-title">Analytics &amp; Reports</h1>
          <p className="sw-subtitle">Portfolio performance and the key risk figures at a glance.</p>
        </div>
      </div>

      <div className="analytics-grid sw-grid sw-grid-2">
        <div className="analytics-card sw-card">
          <div className="sw-card-head">
            <div>
              <h3 className="sw-card-title">Portfolio Performance</h3>
              <p className="sw-card-sub">Revenue (ZWL) by month</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#eceeee" vertical={false} />
              <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#7a858d', fontSize: 11 }} />
              <YAxis axisLine={false} tickLine={false} tick={{ fill: '#7a858d', fontSize: 11 }} width={48} />
              <Tooltip cursor={{ stroke: '#c9cfd1', strokeWidth: 1 }} />
              <Line type="monotone" dataKey="revenue" stroke="#008f86" strokeWidth={2} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: '#ffffff' }} name="Revenue (ZWL)" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="analytics-card sw-card">
          <div className="sw-card-head">
            <h3 className="sw-card-title">Key Metrics</h3>
          </div>
          <div className="metrics-list">
            <div className="metric-item">
              <span>Total Portfolio:</span>
              <strong>ZWL {stats?.total_portfolio_value?.toLocaleString() || 0}</strong>
            </div>
            <div className="metric-item">
              <span>Active Loans:</span>
              <strong>{stats?.active_loans || 0}</strong>
            </div>
            <div className="metric-item">
              <span>PAR 30:</span>
              <strong>{stats?.par_30 || 0}%</strong>
            </div>
            <div className="metric-item">
              <span>PAR 60:</span>
              <strong>{stats?.par_60 || 0}%</strong>
            </div>
            <div className="metric-item">
              <span>PAR 90:</span>
              <strong>{stats?.par_90 || 0}%</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// AdminPanel.js
import React, { useState } from 'react';
import { FiSettings, FiDatabase, FiUsers, FiAlertCircle } from 'react-icons/fi';
import '../styles/AdminPanel.css';

export function AdminPanel() {
  const [activeTab, setActiveTab] = useState('system');

  return (
    <div className="admin-panel">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Administration</div>
          <h1 className="sw-title">Admin Panel</h1>
          <p className="sw-subtitle">System settings, database maintenance and staff access.</p>
        </div>
      </div>

      <div className="admin-tabs sw-tabs sw-mb-6">
        <button 
          className={`tab-btn sw-tab ${activeTab === 'system' ? 'active' : ''}`}
          onClick={() => setActiveTab('system')}
        >
          <FiSettings size={16} />
          System Settings
        </button>
        <button 
          className={`tab-btn sw-tab ${activeTab === 'database' ? 'active' : ''}`}
          onClick={() => setActiveTab('database')}
        >
          <FiDatabase size={16} />
          Database
        </button>
        <button 
          className={`tab-btn sw-tab ${activeTab === 'users' ? 'active' : ''}`}
          onClick={() => setActiveTab('users')}
        >
          <FiUsers size={16} />
          User Management
        </button>
      </div>

      <div className="admin-content">
        {activeTab === 'system' && (
          <div className="admin-section sw-card">
            <h3 className="sw-card-title sw-mb-4">System Configuration</h3>
            <div className="settings-list sw-stack">
              <div className="setting-item form-group">
                <label>Application Name</label>
                <input type="text" defaultValue="Zimbabwe Microlending System" />
              </div>
              <div className="setting-item form-group">
                <label>Support Email</label>
                <input type="email" defaultValue="support@microlending.com" />
              </div>
              <div className="setting-item form-group">
                <label>Currency</label>
                <select defaultValue="ZWL">
                  <option>ZWL (Zimbabwe Dollar)</option>
                  <option>USD (US Dollar)</option>
                </select>
              </div>
              <div><button className="btn-primary">Save Settings</button></div>
            </div>
          </div>
        )}

        {activeTab === 'database' && (
          <div className="admin-section sw-card">
            <h3 className="sw-card-title sw-mb-4">Database Management</h3>
            <div className="db-actions sw-grid sw-grid-2">
              <div className="action-card sw-card sw-card-quiet sw-stack">
                <h4>Database Status</h4>
                <p><span className="sw-chip sw-chip-good sw-chip-dot">Connected</span> SQLite</p>
                <p className="sw-muted">Location: /microlending_dev.db</p>
              </div>
              <div className="action-card sw-card sw-card-quiet sw-stack">
                <h4>Maintenance</h4>
                <button className="btn-secondary">Backup Database</button>
                <button className="btn-secondary">Export Data</button>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'users' && (
          <div className="admin-section sw-card">
            <h3 className="sw-card-title sw-mb-4">User Management</h3>
            <div className="users-list">
              <div className="user-item sw-row-between">
                <span>admin@microlending.com</span>
                <span className="role sw-chip">Administrator</span>
                <button className="btn-secondary small">Edit</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
