import React, { useState, useEffect, useCallback } from 'react';
import { FiSearch, FiPlus, FiEdit2, FiTrash2, FiEye, FiX, FiFolder, FiLock, FiShuffle } from 'react-icons/fi';
import { customerAPI, branchAPI, transferAPI } from '../api';
import CustomerTransfers from '../components/CustomerTransfers';
import '../styles/Customers.css';
import '../styles/CustomerForm.css';
import CustomerDocuments, { REQUIRED_DOCUMENT_TYPES } from '../components/CustomerDocuments';
import { useAuth } from '../auth/AuthContext';
import CustomerAIInsights from '../components/ai/CustomerAIInsights';

const emptyForm = {
  // Personal details
  title: 'Mr',
  first_name: '',
  last_name: '',
  national_id: '',
  date_of_birth: '',
  address: '',
  city: '',
  country: 'Zimbabwe',
  phone: '',
  alternate_phone: '',
  email: '',
  // Employment details
  employment_sector: '',
  workplace_address: '',
  occupation: '',
  employment_number: '',
  employment_status: 'Permanent',
  net_salary: '',
  other_income: '',
  salary_currency: 'USD',
  monthly_expenses: '',
  gender: '',
  area_type: '',
  // Banking details
  bank_name: '',
  bank_branch: '',
  account_number: '',
  // Declaration
  declaration_accepted: false
};

const getMockCustomers = () => [
  {
    customer_id: 'CUST-ED32AAEB',
    title: 'Mr',
    first_name: 'Tendai',
    last_name: 'Mwangi',
    national_id: '63-123456A78',
    date_of_birth: '1988-04-12',
    address: '12 Samora Machel Ave',
    city: 'Harare',
    country: 'Zimbabwe',
    phone: '+263781234567',
    alternate_phone: '+263771111222',
    email: 'tendai@example.com',
    employment_sector: 'Ministry of Health and Child Care',
    workplace_address: 'Parirenyatwa Hospital, Harare',
    occupation: 'Nurse',
    employment_number: 'MOH-44521',
    employment_status: 'Permanent',
    net_salary: 850,
    other_income: 0,
    bank_name: 'CBZ Bank',
    bank_branch: 'Kwame Nkrumah',
    account_number: '01234567890',
    declaration_accepted: true,
    status: 'active',
    date_created: '2026-09-20'
  },
  {
    customer_id: 'CUST-8CC348DD',
    title: 'Mrs',
    first_name: 'Blessing',
    last_name: 'Ndlela',
    national_id: '08-765432B21',
    date_of_birth: '1992-09-03',
    address: '45 Fife Street',
    city: 'Bulawayo',
    country: 'Zimbabwe',
    phone: '+263782345678',
    alternate_phone: '',
    email: 'blessing@example.com',
    employment_sector: 'Ministry of Primary and Secondary Education',
    workplace_address: 'Mzilikazi High School, Bulawayo',
    occupation: 'Teacher',
    employment_number: 'EDU-78210',
    employment_status: 'Permanent',
    net_salary: 620,
    other_income: 150,
    bank_name: 'Stanbic Bank',
    bank_branch: 'Bulawayo Main',
    account_number: '9140001234567',
    declaration_accepted: true,
    status: 'active',
    date_created: '2026-09-21'
  },
  {
    customer_id: 'CUST-72C9F550',
    title: 'Ms',
    first_name: 'Nomsa',
    last_name: 'Sibanda',
    national_id: '29-334455C19',
    date_of_birth: '1995-01-27',
    address: '8 Seke Road, Unit K',
    city: 'Chitungwiza',
    country: 'Zimbabwe',
    phone: '+263783456789',
    alternate_phone: '+263712345000',
    email: 'nomsa@example.com',
    employment_sector: 'Private Sector - Retail',
    workplace_address: 'OK Zimbabwe, Chitungwiza',
    occupation: 'Supervisor',
    employment_number: 'OKZ-3321',
    employment_status: 'Contract',
    net_salary: 540,
    other_income: 0,
    bank_name: 'FBC Bank',
    bank_branch: 'Chitungwiza',
    account_number: '6200123456789',
    declaration_accepted: true,
    status: 'active',
    date_created: '2026-09-22'
  }
];

const getFullName = (customer) =>
  customer.name || `${customer.first_name || ''} ${customer.last_name || ''}`.trim();

const documentsUploaded = (customer) => {
  const uploaded = customer.uploaded_document_types || [];
  return REQUIRED_DOCUMENT_TYPES.filter(type => uploaded.includes(type)).length;
};

const formatMoney = (value, currency) =>
  value || value === 0 ? `${currency || 'USD'} ${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : '—';

function Customers() {
  const { user, can } = useAuth();
  const seesAll = !!user.sees_all_branches;
  const canEdit = can('customers.edit');
  const canDelete = can('customers.delete');
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [showView, setShowView] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [formData, setFormData] = useState(emptyForm);
  const [docsCustomer, setDocsCustomer] = useState(null);
  const [branches, setBranches] = useState([]);
  const [branchFilter, setBranchFilter] = useState('');
  const [showOthers, setShowOthers] = useState(false);
  const [showTransfers, setShowTransfers] = useState(false);
  const [pendingTransfers, setPendingTransfers] = useState(0);
  const canTransfer = can('customers.transfer');

  const fetchCustomers = useCallback(async () => {
    try {
      const response = await customerAPI.listCustomers();
      setCustomers(response.data.customers || []);
    } catch (error) {
      console.error('Error fetching customers:', error);
      // Use mock data
      setCustomers(getMockCustomers());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  useEffect(() => {
    branchAPI.list()
      .then(response => setBranches(response.data.branches || []))
      .catch(() => setBranches([]));
  }, []);

  // Customers belong to real branches, never to the ALL branch
  const homeBranches = branches.filter(b => !b.is_all_branches);
  const unassignedCount = customers.filter(c => !c.branch_id).length;

  // Updates one field in the form (works for text, select, and checkbox)
  const updateField = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setFormData({ ...formData, [field]: value });
  };

  const handleAddCustomer = () => {
    setSelectedCustomer(null);
    setFormData({ ...emptyForm, branch_id: seesAll ? '' : user.branch_id });
    setShowModal(true);
  };

  const handleEditCustomer = (customer) => {
    // Older records may only have "name", so split it into first/last
    const [first = '', ...rest] = (customer.name || '').split(' ');
    setSelectedCustomer(customer);
    setFormData({
      ...emptyForm,
      first_name: customer.first_name || first,
      last_name: customer.last_name || rest.join(' '),
      ...customer
    });
    setShowModal(true);
  };

  const handleViewCustomer = (customer) => {
    setSelectedCustomer(customer);
    setShowView(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.declaration_accepted) {
      alert('The applicant must accept the declaration before saving.');
      return;
    }
    try {
      if (selectedCustomer) {
        await customerAPI.updateCustomer(selectedCustomer.customer_id, formData);
      } else {
        await customerAPI.createCustomer(formData);
      }
      fetchCustomers();
      setShowModal(false);
    } catch (error) {
      console.error('Error saving customer:', error);
      const data = error.response?.data || {};
      const existing = data.existing_customer;
      if (data.code === 'DUPLICATE_CUSTOMER' && existing?.read_only && canTransfer && !seesAll) {
        if (existing.pending_transfer) {
          alert(`${data.error}\n\nA transfer request is already waiting for a decision.`);
          return;
        }
        if (window.confirm(`${data.error}\n\nRequest a transfer of this customer to your branch now?`)) {
          setShowModal(false);
          await requestTransfer(existing);
        }
        return;
      }
      alert(data.error || 'Error saving customer. Please try again.');
    }
  };

  const requestTransfer = async (customer) => {
    const reason = window.prompt(
      `Request transfer of ${getFullName(customer)} from ${customer.branch_name || 'no branch'} to ${user.branch}.\n\n` +
      'Reason (e.g. customer moved, now employed near this branch):'
    );
    if (!reason) return;
    try {
      await customerAPI.requestTransfer(customer.customer_id, reason);
      alert(`Transfer requested. A manager at ${customer.branch_name || 'head office'} must approve it before you can work on this customer.`);
      fetchCustomers();
      loadPendingTransfers();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not request the transfer.');
    }
  };

  const loadPendingTransfers = useCallback(() => {
    transferAPI.list('pending')
      .then(response => setPendingTransfers((response.data.transfers || []).filter(t => t.can_decide).length))
      .catch(() => setPendingTransfers(0));
  }, []);

  useEffect(() => {
    loadPendingTransfers();
  }, [loadPendingTransfers]);

  const handleDeleteCustomer = async (customerId) => {
    if (window.confirm('Are you sure you want to delete this customer?')) {
      try {
        await customerAPI.deleteCustomer(customerId);
        fetchCustomers();
      } catch (error) {
        console.error('Error deleting customer:', error);
      }
    }
  };

  const filteredCustomers = customers.filter(customer => {
    const term = searchTerm.toLowerCase().trim();
    // Branch staff see their own customers; other branches appear when searching or when switched on
    if (!seesAll && customer.read_only && !showOthers && term.length < 3) return false;
    if (branchFilter === 'none' && customer.branch_id) return false;
    if (branchFilter && branchFilter !== 'none' && customer.branch_id !== branchFilter) return false;
    return getFullName(customer).toLowerCase().includes(term) ||
           customer.phone?.includes(searchTerm) ||
           customer.email?.toLowerCase().includes(term) ||
           customer.national_id?.toLowerCase().includes(term) ||
           customer.employment_number?.toLowerCase().includes(term);
  });

  if (loading) {
    return <div className="customers"><div className="loading">Loading customers...</div></div>;
  }

  return (
    <div className="customers">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Clients</div>
          <h1 className="sw-title">Customers</h1>
          <p className="sw-subtitle">
            Everyone who borrows from you: identity, employment and banking details, KYC documents and branch.
          </p>
        </div>
        <div className="sw-head-actions">
          <button onClick={() => setShowTransfers(true)} className="btn-secondary transfers-btn">
            <FiShuffle size={18} />
            Transfers
            {pendingTransfers > 0 && <span className="count-pill">{pendingTransfers}</span>}
          </button>
          {canEdit && (
            <button onClick={handleAddCustomer} className="btn-primary">
              <FiPlus size={20} />
              Add New Customer
            </button>
          )}
        </div>
      </div>

      {!seesAll && user.branch && (
        <p className="branch-scope-note">
          Your branch: <strong>{user.branch}</strong>. Customers of other branches are shown with a
          <FiLock size={12} className="note-lock" /> and are read-only until they are transferred to your branch.
        </p>
      )}
      {seesAll && unassignedCount > 0 && (
        <p className="branch-scope-warning">
          {unassignedCount} customer(s) have no branch yet, so branch staff cannot see them.
          Choose <strong>Unassigned</strong> in the branch filter, then edit each one and set their branch.
        </p>
      )}

      <div className="customers-filter-row">
        <div className="search-bar">
          <FiSearch size={20} className="search-icon" />
          <input
            type="text"
            placeholder="Search by name, phone, email, national ID or employment number..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="search-input"
          />
        </div>
        {!seesAll && (
          <label className="show-others">
            <input type="checkbox" checked={showOthers} onChange={(e) => setShowOthers(e.target.checked)} />
            Show other branches
          </label>
        )}
        {seesAll && (
          <select className="branch-filter" value={branchFilter} onChange={(e) => setBranchFilter(e.target.value)}>
            <option value="">All branches</option>
            <option value="none">Unassigned</option>
            {homeBranches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.name}</option>)}
          </select>
        )}
      </div>

      <div className="customers-table-container">
        <table className="customers-table">
          <thead>
            <tr>
              <th>Customer ID</th>
              <th>Branch</th>
              <th>Name</th>
              <th>National ID</th>
              <th>Phone</th>
              <th>Employer / Sector</th>
              <th className="num">Net Salary</th>
              <th>Documents</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredCustomers.map(customer => (
              <tr key={customer.customer_id || customer.id}>
                <td className="customer-id">{customer.customer_id || customer.id}</td>
                <td>
                  {customer.branch_name || <span className="unassigned">Unassigned</span>}
                  {customer.pending_transfer && (
                    <div className="sub transfer-pending">
                      transfer to {customer.pending_transfer.to_branch} pending
                    </div>
                  )}
                </td>
                <td className="customer-name">
                  {customer.read_only && <FiLock size={13} className="lock-icon" title="Other branch - read only" />}
                  {getFullName(customer)}
                  {customer.read_only && customer.has_active_loan && (
                    <div className="sub other-loan">has an active loan at {customer.branch_name}</div>
                  )}
                </td>
                <td>{customer.national_id || '—'}</td>
                <td>{customer.phone}</td>
                <td>{customer.employment_sector || '—'}</td>
                <td className="num">{formatMoney(customer.net_salary, customer.salary_currency)}</td>
                <td>
                  {customer.read_only ? '—' : (
                  <button
                    className={`docs-badge ${documentsUploaded(customer) === REQUIRED_DOCUMENT_TYPES.length ? 'complete' : 'incomplete'}`}
                    onClick={() => setDocsCustomer(customer)}
                    title="Open documents"
                  >
                    {documentsUploaded(customer)}/{REQUIRED_DOCUMENT_TYPES.length}
                  </button>
                  )}
                </td>
                <td>
                  <span className={`status-badge ${customer.status}`}>
                    {customer.status}
                  </span>
                </td>
                <td className="actions">
                  <button
                    className="btn-icon"
                    onClick={() => handleViewCustomer(customer)}
                    title="View"
                  >
                    <FiEye size={18} />
                  </button>
                  {customer.read_only ? (
                    canTransfer && !customer.pending_transfer && (
                      <button
                        className="btn-icon approve"
                        onClick={() => requestTransfer(customer)}
                        title={`Request transfer to ${user.branch}`}
                      >
                        <FiShuffle size={18} />
                      </button>
                    )
                  ) : (
                  <button
                    className="btn-icon"
                    onClick={() => setDocsCustomer(customer)}
                    title="Documents"
                  >
                    <FiFolder size={18} />
                  </button>
                  )}
                  {canEdit && !customer.read_only && (
                    <button
                      className="btn-icon"
                      onClick={() => handleEditCustomer(customer)}
                      title="Edit"
                    >
                      <FiEdit2 size={18} />
                    </button>
                  )}
                  {canDelete && !customer.read_only && (
                    <button
                      className="btn-icon delete"
                      onClick={() => handleDeleteCustomer(customer.customer_id || customer.id)}
                      title="Delete"
                    >
                      <FiTrash2 size={18} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {filteredCustomers.length === 0 && (
              <tr>
                <td colSpan="10" className="empty-row">No customers match this view.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Documents */}
      {docsCustomer && (
        <CustomerDocuments
          customer={docsCustomer}
          onClose={() => setDocsCustomer(null)}
          onChanged={fetchCustomers}
        />
      )}

      {/* Read-only view of another branch's customer */}
      {showView && selectedCustomer && selectedCustomer.read_only && (
        <div className="modal-overlay" onClick={() => setShowView(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3><FiLock size={18} /> {selectedCustomer.title} {getFullName(selectedCustomer)}</h3>
              <button onClick={() => setShowView(false)} className="btn-close"><FiX size={24} /></button>
            </div>
            <p className="branch-scope-warning">
              This customer belongs to <strong>{selectedCustomer.branch_name || 'no branch'}</strong>.
              You can see their identity details only. To work on them, request a transfer to your branch.
            </p>
            <div className="customer-detail-group">
              <DetailRow label="Customer ID" value={selectedCustomer.customer_id} />
              <DetailRow label="National ID" value={selectedCustomer.national_id} />
              <DetailRow label="Phone" value={selectedCustomer.phone} />
              <DetailRow label="City / Town" value={selectedCustomer.city} />
              <DetailRow label="Home Branch" value={selectedCustomer.branch_name} />
              <DetailRow label="Registered" value={selectedCustomer.date_created} />
              <DetailRow label="Active Loan" value={selectedCustomer.has_active_loan ? `Yes (${selectedCustomer.active_loans})` : 'No'} />
              {selectedCustomer.pending_transfer && (
                <DetailRow
                  label="Transfer"
                  value={`To ${selectedCustomer.pending_transfer.to_branch}, requested by ${selectedCustomer.pending_transfer.requested_by} - awaiting decision`}
                />
              )}
            </div>
            <div className="modal-actions">
              <button onClick={() => setShowView(false)} className="btn-secondary">Close</button>
              {canTransfer && !selectedCustomer.pending_transfer && (
                <button
                  className="btn-primary"
                  onClick={() => { setShowView(false); requestTransfer(selectedCustomer); }}
                >
                  <FiShuffle size={16} /> Request Transfer
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Transfer requests */}
      {showTransfers && (
        <CustomerTransfers
          onClose={() => setShowTransfers(false)}
          onChanged={() => { fetchCustomers(); loadPendingTransfers(); }}
        />
      )}

      {/* View Customer Modal */}
      {showView && selectedCustomer && !selectedCustomer.read_only && (
        <div className="modal-overlay" onClick={() => setShowView(false)}>
          <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{selectedCustomer.title} {getFullName(selectedCustomer)}</h3>
              <button onClick={() => setShowView(false)} className="btn-close">
                <FiX size={24} />
              </button>
            </div>

            <div className="customer-hero">
              <div className="customer-hero-cell">
                <span className="customer-hero-label">Net salary</span>
                <span className="customer-hero-value">
                  {formatMoney(selectedCustomer.net_salary, selectedCustomer.salary_currency)}
                </span>
                <span className="customer-hero-foot">
                  {[selectedCustomer.occupation, selectedCustomer.employment_status].filter(Boolean).join(' · ') || '—'}
                </span>
              </div>
              <div className="customer-hero-cell">
                <span className="customer-hero-label">Required documents</span>
                <span className="customer-hero-value">
                  {documentsUploaded(selectedCustomer)}<small>of {REQUIRED_DOCUMENT_TYPES.length}</small>
                </span>
                <span className="customer-hero-foot">uploaded for a loan application</span>
              </div>
              <div className="customer-hero-cell">
                <span className="customer-hero-label">Status</span>
                <span className="customer-hero-status">
                  <span className={`status-badge ${selectedCustomer.status}`}>{selectedCustomer.status || '—'}</span>
                </span>
                <span className="customer-hero-foot">
                  {selectedCustomer.customer_id} · {selectedCustomer.branch_name || 'Unassigned'}
                </span>
              </div>
            </div>

            <div className="customer-details-grid">
              <div className="customer-detail-group">
                <h4>Personal Details</h4>
                <DetailRow label="Customer ID" value={selectedCustomer.customer_id} />
                <DetailRow label="National ID" value={selectedCustomer.national_id} />
                <DetailRow label="Date of Birth" value={selectedCustomer.date_of_birth} />
                <DetailRow label="Residential Address" value={[selectedCustomer.address, selectedCustomer.city, selectedCustomer.country].filter(Boolean).join(', ')} />
                <DetailRow label="Phone" value={selectedCustomer.phone} />
                <DetailRow label="Alternate Phone" value={selectedCustomer.alternate_phone} />
                <DetailRow label="Email" value={selectedCustomer.email} />
              </div>

              <div className="customer-detail-group">
                <h4>Employment Details</h4>
                <DetailRow label="Ministry / Sector" value={selectedCustomer.employment_sector} />
                <DetailRow label="Workplace Address" value={selectedCustomer.workplace_address} />
                <DetailRow label="Occupation" value={selectedCustomer.occupation} />
                <DetailRow label="Employment Number" value={selectedCustomer.employment_number} />
                <DetailRow label="Employment Status" value={selectedCustomer.employment_status} />
                <DetailRow label="Net Salary" value={formatMoney(selectedCustomer.net_salary, selectedCustomer.salary_currency)} />
                <DetailRow label="Other Income" value={formatMoney(selectedCustomer.other_income, selectedCustomer.salary_currency)} />
                <DetailRow label="Monthly Expenses" value={selectedCustomer.monthly_expenses == null ? null : formatMoney(selectedCustomer.monthly_expenses, selectedCustomer.salary_currency)} />
                <DetailRow label="Gender / Area" value={[selectedCustomer.gender, selectedCustomer.area_type].filter(Boolean).join(' · ') || null} />
              </div>

              <div className="customer-detail-group">
                <h4>Banking Details</h4>
                <DetailRow label="Bank" value={selectedCustomer.bank_name} />
                <DetailRow label="Branch" value={selectedCustomer.bank_branch} />
                <DetailRow label="Account Number" value={selectedCustomer.account_number} />
              </div>

              <div className="customer-detail-group">
                <h4>Declaration</h4>
                <DetailRow
                  label="Declaration Accepted"
                  value={selectedCustomer.declaration_accepted ? 'Yes' : 'No'}
                />
                <DetailRow label="Date Registered" value={selectedCustomer.date_created} />
                <DetailRow label="Registered By" value={selectedCustomer.created_by} />
                <DetailRow label="Branch" value={selectedCustomer.branch_name} />
              </div>
            </div>

            <section className="sw-section">
              <CustomerAIInsights customer={selectedCustomer} canFetch={canEdit} />
            </section>

            <div className="modal-actions">
              <button onClick={() => setShowView(false)} className="btn-secondary">
                Close
              </button>
              <button
                className="btn-secondary"
                onClick={() => {
                  setShowView(false);
                  setDocsCustomer(selectedCustomer);
                }}
              >
                Documents
              </button>
              {canEdit && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setShowView(false);
                    handleEditCustomer(selectedCustomer);
                  }}
                >
                  Edit Customer
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Add / Edit Customer Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{selectedCustomer ? 'Edit Customer' : 'Add New Customer'}</h3>
              <button onClick={() => setShowModal(false)} className="btn-close">
                <FiX size={24} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="modal-form">
              {/* HOME BRANCH */}
              {seesAll ? (
                <div className="form-group">
                  <label>Branch *</label>
                  <select value={formData.branch_id || ''} onChange={updateField('branch_id')} required>
                    <option value="">Choose the branch this customer belongs to...</option>
                    {homeBranches.filter(b => b.is_active).map(b => (
                      <option key={b.branch_id} value={b.branch_id}>{b.name} ({b.code})</option>
                    ))}
                  </select>
                  {selectedCustomer && selectedCustomer.branch_id && formData.branch_id !== selectedCustomer.branch_id && (
                    <small className="field-hint">
                      This moves the customer, with all their loans and payments, to the new branch.
                    </small>
                  )}
                </div>
              ) : (
                <p className="branch-scope-note">Branch: <strong>{user.branch}</strong></p>
              )}

              {/* PERSONAL DETAILS */}
              <h4 className="form-section-title">Personal Details</h4>

              <div className="form-row">
                <div className="form-group form-group-small">
                  <label>Title *</label>
                  <select value={formData.title} onChange={updateField('title')}>
                    <option>Mr</option>
                    <option>Mrs</option>
                    <option>Miss</option>
                    <option>Ms</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>First Name *</label>
                  <input type="text" value={formData.first_name} onChange={updateField('first_name')} required />
                </div>
                <div className="form-group">
                  <label>Surname *</label>
                  <input type="text" value={formData.last_name} onChange={updateField('last_name')} required />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>National ID Number *</label>
                  <input
                    type="text"
                    placeholder="e.g. 63-123456A78"
                    value={formData.national_id}
                    onChange={updateField('national_id')}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Date of Birth *</label>
                  <input type="date" value={formData.date_of_birth} onChange={updateField('date_of_birth')} required />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Gender</label>
                  <select value={formData.gender || ''} onChange={updateField('gender')}>
                    <option value="">Not stated</option>
                    <option>Female</option>
                    <option>Male</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Area</label>
                  <select value={formData.area_type || ''} onChange={updateField('area_type')}>
                    <option value="">Work it out from the town</option>
                    <option>Urban</option>
                    <option>Rural</option>
                  </select>
                </div>
              </div>
              <p className="field-hint neutral">Gender and area are used only to audit the AI for fairness (the four-fifths rule). They are never inputs to the credit score.</p>

              <div className="form-group">
                <label>Residential Address *</label>
                <input type="text" value={formData.address} onChange={updateField('address')} required />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>City / Town *</label>
                  <input type="text" value={formData.city} onChange={updateField('city')} required />
                </div>
                <div className="form-group">
                  <label>Country</label>
                  <input type="text" value={formData.country} onChange={updateField('country')} />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Telephone Number *</label>
                  <input type="tel" placeholder="+263..." value={formData.phone} onChange={updateField('phone')} required />
                </div>
                <div className="form-group">
                  <label>Alternate Number</label>
                  <input type="tel" placeholder="+263..." value={formData.alternate_phone} onChange={updateField('alternate_phone')} />
                </div>
              </div>

              <div className="form-group">
                <label>Email</label>
                <input type="email" value={formData.email} onChange={updateField('email')} />
              </div>

              {/* EMPLOYMENT DETAILS */}
              <h4 className="form-section-title">Employment Details</h4>

              <div className="form-group">
                <label>Ministry / Sector of Employment *</label>
                <input
                  type="text"
                  placeholder="e.g. Ministry of Health and Child Care"
                  value={formData.employment_sector}
                  onChange={updateField('employment_sector')}
                  required
                />
              </div>

              <div className="form-group">
                <label>Workplace Address *</label>
                <input type="text" value={formData.workplace_address} onChange={updateField('workplace_address')} required />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Occupation *</label>
                  <input type="text" value={formData.occupation} onChange={updateField('occupation')} required />
                </div>
                <div className="form-group">
                  <label>Employment Number *</label>
                  <input type="text" value={formData.employment_number} onChange={updateField('employment_number')} required />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Employment Status *</label>
                  <select value={formData.employment_status} onChange={updateField('employment_status')}>
                    <option>Permanent</option>
                    <option>Contract</option>
                    <option>Intern</option>
                    <option>Self-employed</option>
                    <option>Informal</option>
                  </select>
                </div>
                <div className="form-group form-group-small">
                  <label>Paid In</label>
                  <select value={formData.salary_currency || 'USD'} onChange={updateField('salary_currency')}>
                    <option value="USD">USD</option>
                    <option value="ZiG">ZiG</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Net Salary / Monthly Income *</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={formData.net_salary}
                    onChange={updateField('net_salary')}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Other Income</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={formData.other_income}
                    onChange={updateField('other_income')}
                  />
                </div>
                <div className="form-group">
                  <label>Monthly Expenses</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={formData.monthly_expenses ?? ''}
                    onChange={updateField('monthly_expenses')}
                    placeholder="Rent, food, transport…"
                  />
                </div>
              </div>

              {/* BANKING DETAILS */}
              <h4 className="form-section-title">Banking Details</h4>

              <div className="form-row">
                <div className="form-group">
                  <label>Bank Name *</label>
                  <input type="text" value={formData.bank_name} onChange={updateField('bank_name')} required />
                </div>
                <div className="form-group">
                  <label>Branch *</label>
                  <input type="text" value={formData.bank_branch} onChange={updateField('bank_branch')} required />
                </div>
              </div>

              <div className="form-group">
                <label>Account Number *</label>
                <input type="text" value={formData.account_number} onChange={updateField('account_number')} required />
              </div>

              {/* DECLARATION */}
              <h4 className="form-section-title">Declaration</h4>
              <p className="declaration-text">
                I do hereby certify that all the information given in this document is true and correct
                and that I have not held back any information that would negatively affect the decision
                to make the loan. I further agree that as a condition of approval of the loan, loan
                officers or anyone authorized by ELAND Finance Directors will be allowed to seek approval
                from my employer to obtain relevant information on the payment and the use of loan funds
                and any compliance issues with the loan agreement.
              </p>
              <label className="declaration-check">
                <input
                  type="checkbox"
                  checked={formData.declaration_accepted}
                  onChange={updateField('declaration_accepted')}
                />
                The applicant has read and accepted this declaration
              </label>

              <div className="modal-actions">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" className="btn-primary">
                  {selectedCustomer ? 'Update Customer' : 'Add Customer'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function DetailRow({ label, value }) {
  return (
    <div className="customer-detail-row">
      <span className="customer-detail-label">{label}</span>
      <span className="customer-detail-value">{value || '—'}</span>
    </div>
  );
}

export default Customers;
