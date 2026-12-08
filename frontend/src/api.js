import axios from 'axios';

// Development (npm start) talks to the Flask dev server directly. The production build sets
// REACT_APP_API_URL to '' (see .env.production) so calls go to the same origin, where the
// packaged web server forwards /api/* to the backend.
export const API_BASE_URL = process.env.REACT_APP_API_URL ?? 'http://127.0.0.1:5000';
export const TOKEN_KEY = 'zm_lending_token';
const getToken = () => {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch (e) {
    return null;
  }
};

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json'
  }
});

// Send the login token with every request
api.interceptors.request.use(config => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// ============================================================================
// LOGIN & STAFF ADMIN
// ============================================================================

export const authAPI = {
  setupStatus: () => api.get('/api/auth/setup-status'),
  setup: (data) => api.post('/api/auth/setup', data),
  login: (username, password) => api.post('/api/auth/login', { username, password }),
  me: () => api.get('/api/auth/me'),
  logout: () => api.post('/api/auth/logout'),
  changePassword: (currentPassword, newPassword) =>
    api.post('/api/auth/change-password', { current_password: currentPassword, new_password: newPassword })
};

export const adminAPI = {
  listUsers: () => api.get('/api/admin/users'),
  createUser: (data) => api.post('/api/admin/users', data),
  updateUser: (userId, data) => api.put(`/api/admin/users/${userId}`, data),
  resetPassword: (userId, password) => api.post(`/api/admin/users/${userId}/reset-password`, { password }),
  importUsers: (file, confirm = false) => {
    const data = new FormData();
    data.append('file', file);
    data.append('confirm', confirm ? '1' : '0');
    return api.post('/api/admin/users/import', data, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  auditLog: (params = {}) => api.get('/api/admin/audit', { params })
};

export const transferAPI = {
  list: (status) => api.get('/api/v1/transfers', { params: status ? { status } : {} }),
  approve: (transferId, notes) => api.post(`/api/v1/transfers/${transferId}/approve`, { notes }),
  reject: (transferId, notes) => api.post(`/api/v1/transfers/${transferId}/reject`, { notes }),
  cancel: (transferId) => api.post(`/api/v1/transfers/${transferId}/cancel`)
};

export const fxAPI = {
  current: (day) => api.get('/api/v1/fx/current', { params: day ? { date: day } : {} }),
  rates: () => api.get('/api/v1/fx/rates'),
  setRate: (data) => api.post('/api/v1/fx/rates', data)
};

export const productAPI = {
  list: (activeOnly = false) => api.get('/api/v3/products', { params: activeOnly ? { active: 1 } : {} }),
  create: (data) => api.post('/api/v3/products', data),
  update: (productId, data) => api.put(`/api/v3/products/${productId}`, data)
};

export const accountingAPI = {
  accounts: () => api.get('/api/accounting/accounts'),
  createAccount: (data) => api.post('/api/accounting/accounts', data),
  updateAccount: (code, data) => api.put(`/api/accounting/accounts/${code}`, data),
  updateRole: (role, accountCode) => api.put('/api/accounting/roles', { role, account_code: accountCode }),
  journals: (params = {}) => api.get('/api/accounting/journals', { params }),
  journal: (journalId) => api.get(`/api/accounting/journals/${journalId}`),
  postJournal: (data) => api.post('/api/accounting/journals', data),
  reverseJournal: (journalId, reason) => api.post(`/api/accounting/journals/${journalId}/reverse`, { reason }),
  ledger: (code, params = {}) => api.get(`/api/accounting/accounts/${code}/ledger`, { params }),
  settings: () => api.get('/api/accounting/settings'),
  updateSettings: (data) => api.put('/api/accounting/settings', data)
};

export const reportAPI = {
  catalog: () => api.get('/api/reports'),
  run: (key, params = {}) => api.get(`/api/reports/${key}`, { params })
};

export const branchAPI = {
  list: () => api.get('/api/branches'),
  create: (data) => api.post('/api/admin/branches', data),
  update: (branchId, data) => api.put(`/api/admin/branches/${branchId}`, data)
};

// ============================================================================
// CUSTOMERS ENDPOINTS
// ============================================================================

export const customerAPI = {
  listCustomers: () => api.get('/api/v1/customers/list'),
  getCustomer: (customerId) => api.get(`/api/v1/customers/${customerId}`),
  createCustomer: (data) => api.post('/api/v1/customers', data),
  updateCustomer: (customerId, data) => api.put(`/api/v1/customers/${customerId}/update`, data),
  deleteCustomer: (customerId) => api.delete(`/api/v1/customers/${customerId}/delete`),
  getCustomerByPhone: (phone) => api.get(`/api/v1/customers/phone/${phone}`),
  requestTransfer: (customerId, reason) => api.post(`/api/v1/customers/${customerId}/transfer-request`, { reason }),
  listDocuments: (customerId) => api.get(`/api/v1/customers/${customerId}/documents`),
  uploadDocument: (customerId, data) => api.post(`/api/v1/customers/${customerId}/upload-document`, data, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
};

// ============================================================================
// CUSTOMER DOCUMENTS (photos, ID, payslips...)
// ============================================================================

export const documentAPI = {
  getTypes: () => api.get('/api/v1/documents/types'),
  fileUrl: (documentId, download = false) =>
    `${API_BASE_URL}/api/v1/documents/${documentId}/file?token=${encodeURIComponent(getToken() || '')}${download ? '&download=1' : ''}`,
  verify: (documentId, data) => api.put(`/api/v1/documents/${documentId}/verify`, data),
  remove: (documentId) => api.delete(`/api/v1/documents/${documentId}`)
};

// ============================================================================
// KYC ENDPOINTS
// ============================================================================

export const kycAPI = {
  getApplications: () => api.get('/api/v1/kyc/list'),
  getApplication: (applicationId) => api.get(`/api/v1/kyc/${applicationId}`),
  submitApplication: (data) => api.post('/api/v1/kyc/submit', data),
  approveApplication: (applicationId) => api.post(`/api/v1/kyc/${applicationId}/approve`),
  rejectApplication: (applicationId, reason) => api.post(`/api/v1/kyc/${applicationId}/reject`, { reason })
};

// ============================================================================
// CREDIT SCORING ENDPOINTS
// ============================================================================

export const creditScoreAPI = {
  preview: (data) => api.post('/api/v2/credit-score/preview', data),
  rescore: (loanId) => api.post(`/api/v2/credit-score/loans/${loanId}/rescore`),
  model: () => api.get('/api/v2/credit-score/model'),
  train: (file) => {
    if (!file) return api.post('/api/v2/credit-score/model/train');
    const data = new FormData();
    data.append('file', file);
    return api.post('/api/v2/credit-score/model/train', data, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  validation: () => api.get('/api/v2/credit-score/validation')
};

// ============================================================================
// LOAN ENDPOINTS
// ============================================================================

export const loanAPI = {
  listLoans: () => api.get('/api/v3/loans/list'),
  getLoan: (loanId) => api.get(`/api/v3/loans/${loanId}`),
  createLoan: (data) => api.post('/api/v3/loans/create', data),
  updateLoan: (loanId, data) => api.put(`/api/v3/loans/${loanId}/update`, data),
  reviewLoan: (loanId, data) => api.post(`/api/v3/loans/${loanId}/review`, data),
  approveLoan: (loanId, data) => api.post(`/api/v3/loans/${loanId}/approve`, data),
  rejectLoan: (loanId, data) => api.post(`/api/v3/loans/${loanId}/reject`, data),
  disburseLoan: (loanId, data) => api.post(`/api/v3/loans/${loanId}/disburse`, data),
  getPaymentSchedule: (loanId) => api.get(`/api/v3/loans/${loanId}/schedule`),
  getAgreement: (loanId) => api.get(`/api/v3/loans/${loanId}/agreement`)
};

// ============================================================================
// PAYMENT ENDPOINTS
// ============================================================================

export const paymentAPI = {
  listPayments: () => api.get('/api/v4/payments/list'),
  getPayment: (paymentId) => api.get(`/api/v4/payments/${paymentId}`),
  processPayment: (data) => api.post('/api/v4/payments/process', data),
  recordPayment: (loanId, data) => api.post(`/api/v4/payments/${loanId}/record`, data),
  getReconciliation: () => api.get('/api/v4/reconciliation/list'),
  getReceipt: (paymentId) => api.get(`/api/v4/receipts/${paymentId}`),
  getMethods: () => api.get('/api/v4/payments/methods'),
  importPayments: (file, defaults = {}, confirm = false) => {
    const data = new FormData();
    data.append('file', file);
    data.append('confirm', confirm ? '1' : '0');
    Object.entries(defaults).forEach(([key, value]) => data.append(key, value || ''));
    return api.post('/api/v4/payments/import', data, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  reversePayment: (paymentId, data) => api.post(`/api/v4/payments/${paymentId}/reverse`, data),
  getArrears: () => api.get('/api/v4/arrears')
};

// ============================================================================
// ANALYTICS ENDPOINTS
// ============================================================================

export const analyticsAPI = {
  getReport: (start, end, branchId, currency = 'USD') =>
    api.get('/api/v5/analytics/report', { params: { start, end, currency, ...(branchId ? { branch_id: branchId } : {}) } }),
  getDashboardStats: (branchId, currency = 'USD') =>
    api.get('/api/v5/analytics/dashboard-stats', { params: { currency, ...(branchId ? { branch_id: branchId } : {}) } }),
  getDatabaseStats: () => api.get('/api/v5/analytics/database-stats'),
  getPortfolioMetrics: () => api.get('/api/v5/analytics/portfolio-metrics'),
  getPARReport: () => api.get('/api/v5/reporting/par-report'),
  getMISReport: () => api.get('/api/v5/reporting/mis-report'),
  getDashboard: () => api.get('/api/v5/dashboards/main'),
  exportReport: (format = 'csv') => api.get(`/api/v5/export/report?format=${format}`)
};

// ============================================================================
// AI-CREDIT ENGINE (XGBoost + SHAP + Isolation Forest + fairness + STP + risk)
// ============================================================================

export const aiAPI = {
  model: () => api.get('/api/ai/model'),
  train: (options = {}) => api.post('/api/ai/model/train', options),
  policy: () => api.get('/api/ai/policy'),
  updatePolicy: (data) => api.put('/api/ai/policy', data),
  preview: (data) => api.post('/api/ai/score/preview', data),
  loan: (loanId) => api.get(`/api/ai/loans/${loanId}`),
  rescore: (loanId, refreshTelemetry = false) => api.post(`/api/ai/loans/${loanId}/rescore`, { refresh_telemetry: refreshTelemetry }),
  fetchTelemetry: (customerId) => api.post(`/api/ai/customers/${customerId}/telemetry`),
  health: (customerId) => api.get(`/api/ai/customers/${customerId}/health`),
  fairness: () => api.get('/api/ai/fairness'),
  portfolio: () => api.get('/api/ai/portfolio'),
  stress: (params) => api.post('/api/ai/stress', params),
  insights: () => api.get('/api/ai/insights'),
  verifyAudit: () => api.get('/api/admin/audit/verify')
};

// Borrower portal: no login, so it uses a bare client that never sends a staff token
export const publicAPI = {
  track: (reference, nationalId) =>
    axios.post(`${API_BASE_URL}/api/public/track`, { reference, national_id: nationalId })
};

// ============================================================================
// SYSTEM ENDPOINTS
// ============================================================================

export const systemAPI = {
  getHealth: () => api.get('/health'),
  getDatabaseInfo: () => api.get('/database/info'),
  getSystemStatus: () => api.get('/')
};

// Error handler
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response) {
      const code = error.response.data?.code;
      // Session expired or signed out elsewhere: send the user back to the login screen
      if (error.response.status === 401 && code === 'LOGIN_REQUIRED') {
        window.dispatchEvent(new Event('auth:expired'));
      }
      if (error.response.status === 403 && code === 'PASSWORD_CHANGE_REQUIRED') {
        window.dispatchEvent(new Event('auth:password-change'));
      }
      console.error('API Error:', error.response.status, error.response.data);
    } else if (error.request) {
      console.error('No response received:', error.request);
    } else {
      console.error('Error:', error.message);
    }
    return Promise.reject(error);
  }
);

export default api;
