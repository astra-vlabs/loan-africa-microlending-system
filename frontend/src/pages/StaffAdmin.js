import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  FiUserPlus, FiEdit2, FiKey, FiUserX, FiUserCheck, FiUnlock, FiX, FiRefreshCw, FiSearch, FiCheck,
  FiMapPin, FiPlus, FiUpload
} from 'react-icons/fi';
import { adminAPI, branchAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import ImportStaff from '../components/ImportStaff';
import '../styles/Loans.css';
import '../styles/CustomerForm.css';
import '../styles/LoanForm.css';
import '../styles/Payments.css';
import '../styles/StaffAdmin.css';

const FALLBACK_ROLES = ['Administrator', 'Operations Manager', 'Branch Manager', 'Loan Officer', 'Finance Officer'];
const FALLBACK_BRANCH_ROLES = ['Branch Manager', 'Finance Officer', 'Loan Officer'];
const emptyBranch = { name: '', code: '', address: '', city: '', phone: '', email: '' };

const PERMISSION_LABELS = {
  'customers.edit': 'Register and edit customers',
  'customers.delete': 'Delete customers',
  'documents.upload': 'Upload customer documents',
  'documents.verify': 'Verify or reject documents',
  'loans.apply': 'Submit loan applications',
  'loans.review': 'Review and verify loans (1st signature)',
  'loans.approve': 'Approve loans (2nd signature)',
  'loans.reject': 'Reject loans',
  'loans.disburse': 'Disburse loans',
  'payments.record': 'Record payments',
  'payments.reverse': 'Reverse payments',
  'users.manage': 'Manage staff accounts',
  'audit.view': 'View audit log'
};

const ACTION_LABELS = {
  'auth.login': 'Logged in', 'auth.logout': 'Logged out', 'auth.login_failed': 'Failed login',
  'auth.password_changed': 'Changed password', 'system.setup': 'System setup',
  'branch.create': 'Branch created', 'branch.update': 'Branch updated',
  'staff.create': 'Staff created', 'staff.update': 'Staff updated', 'staff.password_reset': 'Password reset',
  'customer.create': 'Customer registered', 'customer.update': 'Customer edited', 'customer.delete': 'Customer deleted',
  'document.upload': 'Document uploaded', 'document.verified': 'Document verified',
  'document.rejected': 'Document rejected', 'document.pending': 'Document reset', 'document.delete': 'Document deleted',
  'loan.apply': 'Loan application', 'loan.review': 'Loan reviewed', 'loan.approve': 'Loan approved',
  'loan.reject': 'Loan rejected', 'loan.disburse': 'Loan disbursed',
  'payment.record': 'Payment recorded', 'payment.reverse': 'Payment reversed'
};

// Temporary password with letters and numbers, avoiding look-alike characters
const generatePassword = () => {
  const letters = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ';
  const digits = '23456789';
  const pick = (set) => set[Math.floor(Math.random() * set.length)];
  let password = pick(letters) + pick(digits);
  for (let i = 0; i < 8; i++) password += pick(letters + digits);
  return password.split('').sort(() => Math.random() - 0.5).join('');
};

const emptyStaff = { full_name: '', username: '', email: '', phone: '', role: 'Loan Officer', branch_id: '', password: '' };

const money = (totals = {}) => {
  const parts = Object.entries(totals).filter(([, v]) => v)
    .map(([cur, v]) => `${cur} ${Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
  return parts.length ? parts.join(' · ') : '—';
};

const formatTime = (iso) => (iso ? new Date(iso).toLocaleString('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
}) : '—');

function StaffAdmin() {
  const { user: me } = useAuth();
  const [tab, setTab] = useState('staff');
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState(FALLBACK_ROLES);
  const [permissions, setPermissions] = useState({});
  const [branchRoles, setBranchRoles] = useState(FALLBACK_BRANCH_ROLES);
  const [branches, setBranches] = useState([]);
  const [editingBranch, setEditingBranch] = useState(null); // null | 'new' | branch object
  const [branchForm, setBranchForm] = useState(emptyBranch);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null); // null | 'new' | user object
  const [form, setForm] = useState(emptyStaff);
  const [saving, setSaving] = useState(false);
  const [newPassword, setNewPassword] = useState(null); // { name, username, password }
  const [showImport, setShowImport] = useState(false);

  const [audit, setAudit] = useState([]);
  const [auditFilter, setAuditFilter] = useState({ user: '', action: '', entity: '' });
  const [auditLoading, setAuditLoading] = useState(false);

  const loadUsers = useCallback(async () => {
    try {
      const response = await adminAPI.listUsers();
      setUsers(response.data.users || []);
      setRoles(response.data.roles || FALLBACK_ROLES);
      setPermissions(response.data.permissions || {});
      setBranchRoles(response.data.branch_roles || FALLBACK_BRANCH_ROLES);
    } catch (error) {
      console.error('Error loading staff:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadBranches = useCallback(async () => {
    try {
      const response = await branchAPI.list();
      setBranches(response.data.branches || []);
    } catch (error) {
      console.error('Error loading branches:', error);
    }
  }, []);

  const loadAudit = useCallback(async (filters) => {
    setAuditLoading(true);
    try {
      const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
      const response = await adminAPI.auditLog(params);
      setAudit(response.data.entries || []);
    } catch (error) {
      console.error('Error loading audit log:', error);
    } finally {
      setAuditLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
    loadBranches();
  }, [loadUsers, loadBranches]);

  useEffect(() => {
    if (tab === 'audit') loadAudit(auditFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, loadAudit]);

  const openNew = () => {
    const activeBranches = branches.filter(b => b.is_active);
    setForm({
      ...emptyStaff,
      branch_id: activeBranches.length === 1 ? activeBranches[0].branch_id : '',
      password: generatePassword()
    });
    setEditing('new');
  };

  const openEdit = (staff) => {
    setForm({
      full_name: staff.full_name, username: staff.username, email: staff.email || '',
      phone: staff.phone || '', role: staff.role, branch_id: staff.branch_id || '', password: ''
    });
    setEditing(staff);
  };

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editing === 'new') {
        await adminAPI.createUser(form);
        setNewPassword({ name: form.full_name, username: form.username.trim().toLowerCase(), password: form.password });
      } else {
        const { full_name, email, phone, role, branch_id } = form;
        await adminAPI.updateUser(editing.user_id, { full_name, email, phone, role, branch_id });
      }
      setEditing(null);
      loadUsers();
      loadBranches();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not save the staff member.');
    } finally {
      setSaving(false);
    }
  };

  const resetPassword = async (staff) => {
    if (!window.confirm(`Reset the password for ${staff.full_name}? They will be signed out and must choose a new password.`)) return;
    const password = generatePassword();
    try {
      await adminAPI.resetPassword(staff.user_id, password);
      setNewPassword({ name: staff.full_name, username: staff.username, password });
      loadUsers();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not reset the password.');
    }
  };

  const toggleActive = async (staff) => {
    const action = staff.is_active ? 'Deactivate' : 'Reactivate';
    if (!window.confirm(`${action} ${staff.full_name}?${staff.is_active ? ' They will be signed out immediately.' : ''}`)) return;
    try {
      await adminAPI.updateUser(staff.user_id, { is_active: !staff.is_active });
      loadUsers();
    } catch (error) {
      alert(error.response?.data?.error || `Could not ${action.toLowerCase()} the account.`);
    }
  };

  const unlock = async (staff) => {
    try {
      await adminAPI.updateUser(staff.user_id, { unlock: true });
      loadUsers();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not unlock the account.');
    }
  };

  // ---- Branches ----
  const openBranch = (branch) => {
    setBranchForm(branch === 'new' ? emptyBranch : {
      name: branch.name, code: branch.code, address: branch.address || '',
      city: branch.city || '', phone: branch.phone || '', email: branch.email || ''
    });
    setEditingBranch(branch);
  };

  const saveBranch = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingBranch === 'new') await branchAPI.create(branchForm);
      else await branchAPI.update(editingBranch.branch_id, branchForm);
      setEditingBranch(null);
      loadBranches();
      loadUsers();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not save the branch.');
    } finally {
      setSaving(false);
    }
  };

  const toggleBranch = async (branch) => {
    const action = branch.is_active ? 'Close' : 'Reopen';
    if (!window.confirm(`${action} the ${branch.name} branch?`)) return;
    try {
      await branchAPI.update(branch.branch_id, { is_active: !branch.is_active });
      loadBranches();
    } catch (error) {
      alert(error.response?.data?.error || `Could not ${action.toLowerCase()} the branch.`);
    }
  };

  const updateBranchField = (field) => (e) => setBranchForm({ ...branchForm, [field]: e.target.value });
  const activeBranches = branches.filter(b => b.is_active);
  const branchRequired = branchRoles.includes(form.role);

  const permissionKeys = Object.keys(PERMISSION_LABELS);

  return (
    <div className="loans staff-admin">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Administration</div>
          <h1 className="sw-title">Staff &amp; access</h1>
          <p className="sw-subtitle">Who can sign in, which branch they see, what each role may do, and a record of every action.</p>
        </div>
        <div className="sw-head-actions">
          {tab === 'staff' && (
            <>
              <button className="btn-secondary import-btn" onClick={() => setShowImport(true)}>
                <FiUpload size={18} /> Import Staff
              </button>
              <button className="btn-primary" onClick={openNew}>
                <FiUserPlus size={20} /> Add Staff Member
              </button>
            </>
          )}
          {tab === 'branches' && (
            <button className="btn-primary" onClick={() => openBranch('new')}>
              <FiPlus size={20} /> Add Branch
            </button>
          )}
        </div>
      </div>

      <div className="filters-section">
        <div className="sw-tabs">
          <button className={`sw-tab ${tab === 'staff' ? 'active' : ''}`} onClick={() => setTab('staff')}>
            Staff Accounts ({users.length})
          </button>
          <button className={`sw-tab ${tab === 'branches' ? 'active' : ''}`} onClick={() => setTab('branches')}>
            Branches ({branches.length})
          </button>
          <button className={`sw-tab ${tab === 'roles' ? 'active' : ''}`} onClick={() => setTab('roles')}>Roles & Permissions</button>
          <button className={`sw-tab ${tab === 'audit' ? 'active' : ''}`} onClick={() => setTab('audit')}>Audit Log</button>
        </div>
        <Link to="/admin/system" className="staff-system-link">System settings</Link>
      </div>

      {tab === 'staff' && (
        <div className="loans-table-container">
          <table className="loans-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Username</th>
                <th>Role</th>
                <th>Branch</th>
                <th>Status</th>
                <th>Last Login</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan="7" className="empty-row">Loading...</td></tr>}
              {users.map(staff => (
                <tr key={staff.user_id} className={staff.is_active ? '' : 'row-inactive'}>
                  <td className="customer-name">
                    {staff.full_name}
                    {staff.user_id === me.user_id && <span className="staff-you">you</span>}
                    {staff.email && <div className="sub">{staff.email}</div>}
                  </td>
                  <td>{staff.username}</td>
                  <td><span className={`role-badge role-${staff.role.split(' ')[0].toLowerCase()}`}>{staff.role}</span></td>
                  <td>
                    {staff.branch || <span className="sub">No branch</span>}
                    {(staff.role === 'Administrator' || !staff.branch_id ||
                      branches.find(b => b.branch_id === staff.branch_id)?.is_all_branches) && (
                      <div className="sub">sees all branches</div>
                    )}
                  </td>
                  <td>
                    <span className={`status-badge ${staff.is_active ? 'completed' : 'rejected'}`}>
                      {staff.is_active ? 'active' : 'deactivated'}
                    </span>
                    {staff.locked && <div><span className="status-badge overdue">locked</span></div>}
                    {staff.must_change_password && staff.is_active && <div className="sub">must change password</div>}
                  </td>
                  <td>{formatTime(staff.last_login)}</td>
                  <td className="actions">
                    <button className="btn-icon" onClick={() => openEdit(staff)} title="Edit"><FiEdit2 size={18} /></button>
                    <button className="btn-icon" onClick={() => resetPassword(staff)} title="Reset password"><FiKey size={18} /></button>
                    {staff.locked && (
                      <button className="btn-icon approve" onClick={() => unlock(staff)} title="Unlock"><FiUnlock size={18} /></button>
                    )}
                    {staff.user_id !== me.user_id && (
                      <button
                        className={`btn-icon ${staff.is_active ? 'delete' : 'approve'}`}
                        onClick={() => toggleActive(staff)}
                        title={staff.is_active ? 'Deactivate' : 'Reactivate'}
                      >
                        {staff.is_active ? <FiUserX size={18} /> : <FiUserCheck size={18} />}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'branches' && (
        <div className="loans-table-container">
          {branches.length === 0 && (
            <p className="staff-note">
              No branches yet. Click <strong>Add Branch</strong> to create your first one, for example "Harare Main".
            </p>
          )}
          {branches.length > 0 && (
            <table className="loans-table">
              <thead>
                <tr>
                  <th>Branch</th>
                  <th>Code</th>
                  <th>Contact</th>
                  <th>Staff</th>
                  <th>Customers</th>
                  <th>Active Loans</th>
                  <th>Outstanding</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {branches.map(branch => (
                  <tr key={branch.branch_id} className={branch.is_active ? '' : 'row-inactive'}>
                    <td className="customer-name">
                      <FiMapPin size={13} /> {branch.name}
                      {branch.is_all_branches && <span className="staff-you">sees all branches</span>}
                      {(branch.address || branch.city) && (
                        <div className="sub">{[branch.address, branch.city].filter(Boolean).join(', ')}</div>
                      )}
                    </td>
                    <td className="loan-id">{branch.code}</td>
                    <td>
                      {branch.phone || '—'}
                      {branch.email && <div className="sub">{branch.email}</div>}
                    </td>
                    <td>{branch.staff_count}</td>
                    <td>{branch.customer_count}</td>
                    <td>{branch.active_loans}</td>
                    <td>{money(branch.outstanding_by_currency)}</td>
                    <td>
                      <span className={`status-badge ${branch.is_active ? 'completed' : 'rejected'}`}>
                        {branch.is_active ? 'open' : 'closed'}
                      </span>
                    </td>
                    <td className="actions">
                      <button className="btn-icon" onClick={() => openBranch(branch)} title="Edit"><FiEdit2 size={18} /></button>
                      {!branch.is_all_branches && (
                        <button
                          className={`btn-icon ${branch.is_active ? 'delete' : 'approve'}`}
                          onClick={() => toggleBranch(branch)}
                          title={branch.is_active ? 'Close branch' : 'Reopen branch'}
                        >
                          {branch.is_active ? <FiX size={18} /> : <FiCheck size={18} />}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === 'roles' && (
        <div className="loans-table-container">
          <table className="loans-table permissions-table">
            <thead>
              <tr>
                <th>Permission</th>
                {roles.map(role => <th key={role}>{role}</th>)}
              </tr>
            </thead>
            <tbody>
              {permissionKeys.map(key => (
                <tr key={key}>
                  <td>{PERMISSION_LABELS[key]}</td>
                  {roles.map(role => (
                    <td key={role} className="perm-cell">
                      {(permissions[key] || []).includes(role) ? <FiCheck size={18} /> : ''}
                    </td>
                  ))}
                </tr>
              ))}
              <tr>
                <td>View customers, loans, payments and dashboard</td>
                {roles.map(role => <td key={role} className="perm-cell"><FiCheck size={18} /></td>)}
              </tr>
            </tbody>
          </table>
          <p className="staff-note">
            The manager who reviews a loan can never be the one who approves it, whatever their role.
          </p>
        </div>
      )}

      {tab === 'audit' && (
        <>
          <form
            className="audit-filters"
            onSubmit={(e) => { e.preventDefault(); loadAudit(auditFilter); }}
          >
            <input
              placeholder="Staff name"
              value={auditFilter.user}
              onChange={(e) => setAuditFilter({ ...auditFilter, user: e.target.value })}
            />
            <select value={auditFilter.action} onChange={(e) => setAuditFilter({ ...auditFilter, action: e.target.value })}>
              <option value="">All actions</option>
              <option value="auth">Logins</option>
              <option value="staff">Staff accounts</option>
              <option value="customer">Customers</option>
              <option value="document">Documents</option>
              <option value="loan">Loans</option>
              <option value="payment">Payments</option>
            </select>
            <input
              placeholder="Loan / customer / receipt ID"
              value={auditFilter.entity}
              onChange={(e) => setAuditFilter({ ...auditFilter, entity: e.target.value })}
            />
            <button type="submit" className="btn-primary"><FiSearch size={16} /> Search</button>
            <button type="button" className="btn-secondary" onClick={() => loadAudit(auditFilter)} title="Refresh">
              <FiRefreshCw size={16} />
            </button>
          </form>
          <div className="loans-table-container">
            <table className="loans-table">
              <thead>
                <tr><th>Date & Time</th><th>Staff</th><th>Action</th><th>Record</th><th>Details</th></tr>
              </thead>
              <tbody>
                {auditLoading && <tr><td colSpan="5" className="empty-row">Loading...</td></tr>}
                {!auditLoading && audit.length === 0 && <tr><td colSpan="5" className="empty-row">No entries found.</td></tr>}
                {!auditLoading && audit.map(entry => (
                  <tr key={entry.id} className={entry.action === 'auth.login_failed' ? 'row-warning' : ''}>
                    <td>{formatTime(entry.time)}</td>
                    <td className="customer-name">{entry.user}</td>
                    <td>{ACTION_LABELS[entry.action] || entry.action}</td>
                    <td className="loan-id">{entry.entity_id}</td>
                    <td>{entry.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Add / edit staff */}
      {editing && (
        <div className="modal-overlay" onClick={() => setEditing(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editing === 'new' ? 'Add Staff Member' : `Edit ${editing.full_name}`}</h3>
              <button onClick={() => setEditing(null)} className="btn-close"><FiX size={24} /></button>
            </div>
            <form onSubmit={handleSave} className="modal-form">
              <div className="form-group">
                <label>Full Name *</label>
                <input type="text" value={form.full_name} onChange={update('full_name')} required />
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Username *</label>
                  <input
                    type="text"
                    value={form.username}
                    onChange={update('username')}
                    placeholder="e.g. r.moyo"
                    required
                    disabled={editing !== 'new'}
                  />
                </div>
                <div className="form-group">
                  <label>Role *</label>
                  <select value={form.role} onChange={update('role')}>
                    {roles.map(role => <option key={role}>{role}</option>)}
                  </select>
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Branch {branchRequired ? '*' : ''}</label>
                  <select value={form.branch_id} onChange={update('branch_id')} required={branchRequired}>
                    <option value="">
                      {branchRequired ? 'Choose a branch...' : 'No branch (sees all branches)'}
                    </option>
                    {activeBranches.map(b => (
                      <option key={b.branch_id} value={b.branch_id}>
                        {b.is_all_branches ? `${b.name} - sees all branches` : `${b.name} (${b.code})`}
                      </option>
                    ))}
                  </select>
                  {activeBranches.length === 0 && (
                    <small className="field-hint">Create a branch first on the Branches tab.</small>
                  )}
                  {form.role !== 'Administrator' && (
                    <small className="field-hint neutral">
                      {activeBranches.find(b => b.branch_id === form.branch_id)?.is_all_branches || !form.branch_id
                        ? 'Will see customers, loans and payments of every branch.'
                        : 'Will only see customers, loans and payments of this branch.'}
                    </small>
                  )}
                </div>
                <div className="form-group">
                  <label>Phone</label>
                  <input type="tel" value={form.phone} onChange={update('phone')} />
                </div>
              </div>
              <div className="form-group">
                <label>Email</label>
                <input type="email" value={form.email} onChange={update('email')} />
              </div>
              {editing === 'new' && (
                <div className="form-group">
                  <label>Temporary Password *</label>
                  <div className="temp-password">
                    <input type="text" value={form.password} onChange={update('password')} required />
                    <button type="button" className="btn-secondary" onClick={() => setForm({ ...form, password: generatePassword() })}>
                      <FiRefreshCw size={14} /> New
                    </button>
                  </div>
                  <small className="field-hint neutral">They will be asked to choose their own password when they first log in.</small>
                </div>
              )}
              {editing !== 'new' && editing.role !== form.role && (
                <p className="repayment-warning docs-missing-warning">
                  Changing the role signs {editing.full_name} out so the new permissions take effect.
                </p>
              )}
              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={saving}>
                  {saving ? 'Saving...' : editing === 'new' ? 'Create Account' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add / edit branch */}
      {editingBranch && (
        <div className="modal-overlay" onClick={() => setEditingBranch(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editingBranch === 'new' ? 'Add Branch' : `Edit ${editingBranch.name}`}</h3>
              <button onClick={() => setEditingBranch(null)} className="btn-close"><FiX size={24} /></button>
            </div>
            <form onSubmit={saveBranch} className="modal-form">
              <div className="form-row">
                <div className="form-group">
                  <label>Branch Name *</label>
                  <input type="text" value={branchForm.name} onChange={updateBranchField('name')} placeholder="e.g. Harare Main" required />
                </div>
                <div className="form-group form-group-small" style={{ flexBasis: 140 }}>
                  <label>Code</label>
                  <input
                    type="text"
                    maxLength={10}
                    value={branchForm.code}
                    onChange={(e) => setBranchForm({ ...branchForm, code: e.target.value.toUpperCase() })}
                    placeholder="Auto"
                  />
                </div>
              </div>
              <div className="form-group">
                <label>Address</label>
                <input type="text" value={branchForm.address} onChange={updateBranchField('address')} />
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>City / Town</label>
                  <input type="text" value={branchForm.city} onChange={updateBranchField('city')} />
                </div>
                <div className="form-group">
                  <label>Phone</label>
                  <input type="tel" value={branchForm.phone} onChange={updateBranchField('phone')} />
                </div>
              </div>
              <div className="form-group">
                <label>Email</label>
                <input type="email" value={branchForm.email} onChange={updateBranchField('email')} />
              </div>
              <small className="field-hint neutral">
                The address and phone number are printed on receipts issued at this branch.
              </small>
              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setEditingBranch(null)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={saving}>
                  {saving ? 'Saving...' : editingBranch === 'new' ? 'Create Branch' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showImport && (
        <ImportStaff
          branches={branches}
          onClose={() => setShowImport(false)}
          onImported={() => { loadUsers(); loadBranches(); }}
        />
      )}

      {/* Show a new temporary password once */}
      {newPassword && (
        <div className="modal-overlay" onClick={() => setNewPassword(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Login Details for {newPassword.name}</h3>
              <button onClick={() => setNewPassword(null)} className="btn-close"><FiX size={24} /></button>
            </div>
            <div className="credentials-box">
              <div><span>Username</span><strong>{newPassword.username}</strong></div>
              <div><span>Temporary password</span><strong className="mono">{newPassword.password}</strong></div>
            </div>
            <p className="staff-note">
              Give these details to {newPassword.name} in person. This password is shown only once. They must
              change it when they first log in.
            </p>
            <div className="modal-actions">
              <button className="btn-primary" onClick={() => setNewPassword(null)}>Done</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StaffAdmin;
