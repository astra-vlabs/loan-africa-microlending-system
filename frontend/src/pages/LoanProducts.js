import React, { useState, useEffect, useCallback } from 'react';
import { FiPlus, FiEdit2, FiX, FiPackage, FiPause, FiPlay } from 'react-icons/fi';
import { productAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import { formatMoney } from '../utils/currency';
import '../styles/Loans.css';
import '../styles/CustomerForm.css';
import '../styles/LoanForm.css';
import '../styles/Payments.css';
import '../styles/Products.css';

const emptyProduct = {
  name: '', code: '', description: '', currencies: ['USD'],
  min_amount_usd: '', max_amount_usd: '', min_amount_zig: '', max_amount_zig: '',
  min_term: 1, max_term: 12, default_term: '',
  interest_rate: 20, min_interest_rate: '', max_interest_rate: '',
  admin_fee_rate: 2, penalty_rate: 5, penalty_grace_days: 0, default_days: 15,
  max_salary_share: 40, eligible_employment: ['Permanent', 'Contract', 'Intern']
};
const EMPLOYMENT = ['Permanent', 'Contract', 'Intern'];

const range = (low, high, format = (v) => v) => {
  if (low == null && high == null) return 'Any';
  if (low == null) return `Up to ${format(high)}`;
  if (high == null) return `From ${format(low)}`;
  return `${format(low)} – ${format(high)}`;
};

function LoanProducts() {
  const { can } = useAuth();
  const canManage = can('products.manage');
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null);   // null | 'new' | product
  const [form, setForm] = useState(emptyProduct);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await productAPI.list();
      setProducts(response.data.products || []);
    } catch (error) {
      console.error('Error loading products:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const open = (product) => {
    if (product === 'new') {
      setForm(emptyProduct);
    } else {
      const f = { ...emptyProduct };
      Object.keys(emptyProduct).forEach(key => {
        f[key] = product[key] === null || product[key] === undefined ? '' : product[key];
      });
      setForm(f);
    }
    setEditing(product);
  };

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const toggleList = (field, value) => {
    const list = form[field].includes(value) ? form[field].filter(v => v !== value) : [...form[field], value];
    setForm({ ...form, [field]: list });
  };

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editing === 'new') await productAPI.create(form);
      else await productAPI.update(editing.product_id, form);
      setEditing(null);
      load();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not save the product.');
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (product) => {
    const action = product.is_active ? 'Close' : 'Reopen';
    const note = product.is_active ? ' No new applications can be made; existing loans are not affected.' : '';
    if (!window.confirm(`${action} ${product.name}?${note}`)) return;
    try {
      await productAPI.update(product.product_id, { is_active: !product.is_active });
      load();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not update the product.');
    }
  };

  const numberField = (label, field, props = {}) => (
    <div className="form-group">
      <label>{label}</label>
      <input type="number" step="any" value={form[field]} onChange={update(field)} {...props} />
    </div>
  );

  return (
    <div className="loans products-page">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Lending</div>
          <h1 className="sw-title">Loan products</h1>
          <p className="sw-subtitle">The limits, pricing and eligibility rules each loan application starts from.</p>
        </div>
        <div className="sw-head-actions">
          {canManage && (
            <button className="btn-primary" onClick={() => open('new')}>
              <FiPlus size={20} /> New Product
            </button>
          )}
        </div>
      </div>
      <p className="branch-scope-note">
        Each product sets its own limits and pricing. Loans keep the terms they were given, even if the product is changed later.
        Creating a product also creates its loan accounts in the chart of accounts.
      </p>

      {loading && <div className="loading">Loading products...</div>}
      {!loading && products.length === 0 && (
        <div className="product-empty">
          <FiPackage size={40} />
          <p>No loan products yet.{canManage ? ' Click "New Product" to set up the first one.' : ''}</p>
        </div>
      )}

      <div className="product-grid">
        {products.map(p => (
          <div key={p.product_id} className={`product-card ${p.is_active ? '' : 'closed'}`}>
            <div className="product-card-head">
              <div>
                <h3>{p.name}</h3>
                <span className="product-code">{p.code}</span>
                {p.currencies.map(cur => <span key={cur} className={`ccy-tag ${cur}`}>{cur}</span>)}
                {!p.is_active && <span className="status-badge rejected">closed</span>}
              </div>
              {canManage && (
                <div className="product-actions">
                  <button className="btn-icon" onClick={() => open(p)} title="Edit"><FiEdit2 size={17} /></button>
                  <button className={`btn-icon ${p.is_active ? 'delete' : 'approve'}`} onClick={() => toggleActive(p)}
                    title={p.is_active ? 'Close to new loans' : 'Reopen'}>
                    {p.is_active ? <FiPause size={17} /> : <FiPlay size={17} />}
                  </button>
                </div>
              )}
            </div>
            {p.description && <p className="product-desc">{p.description}</p>}
            <dl className="product-terms">
              <dt>Interest</dt><dd>{p.interest_rate}% p.a. <small>({range(p.min_interest_rate, p.max_interest_rate, v => `${v}%`)})</small></dd>
              <dt>Term</dt><dd>{p.min_term} – {p.max_term} months{p.default_term ? ` (usually ${p.default_term})` : ''}</dd>
              {p.currencies.includes('USD') && (
                <><dt>Amount (USD)</dt><dd>{range(p.min_amount_usd, p.max_amount_usd, v => formatMoney(v, 'USD'))}</dd></>
              )}
              {p.currencies.includes('ZiG') && (
                <><dt>Amount (ZiG)</dt><dd>{range(p.min_amount_zig, p.max_amount_zig, v => formatMoney(v, 'ZiG'))}</dd></>
              )}
              <dt>Admin fee</dt><dd>{p.admin_fee_rate}% <small>(added to the loan)</small></dd>
              <dt>Penalty</dt><dd>{p.penalty_rate}% per month{p.penalty_grace_days ? ` after ${p.penalty_grace_days} days' grace` : ''}</dd>
              <dt>Default</dt><dd>after {p.default_days} days overdue</dd>
              <dt>Affordability</dt><dd>{p.max_salary_share ? `instalment up to ${p.max_salary_share}% of net salary` : 'no guideline'}</dd>
              <dt>Who can apply</dt><dd>{p.eligible_employment.join(', ')}</dd>
              <dt>GL accounts</dt><dd>{p.gl_accounts.filter(a => !a.is_header).map(a => a.code).join(', ') || '—'}</dd>
            </dl>
            <div className="product-foot">
              {p.open_loans} open loan(s) · {p.total_loans} in total
            </div>
          </div>
        ))}
      </div>

      {editing && (
        <div className="modal-overlay" onClick={() => setEditing(null)}>
          <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editing === 'new' ? 'New Loan Product' : `Edit ${editing.name}`}</h3>
              <button onClick={() => setEditing(null)} className="btn-close"><FiX size={24} /></button>
            </div>
            <form onSubmit={save} className="modal-form">
              <h4 className="form-section-title">Product</h4>
              <div className="form-row">
                <div className="form-group">
                  <label>Product Name *</label>
                  <input type="text" value={form.name} onChange={update('name')} placeholder="e.g. Civil Servants Payroll" required />
                </div>
                <div className="form-group form-group-small" style={{ flexBasis: 140 }}>
                  <label>Code *</label>
                  <input type="text" maxLength={10} value={form.code}
                    onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="e.g. CSP" required />
                </div>
              </div>
              <div className="form-group">
                <label>Description</label>
                <input type="text" value={form.description} onChange={update('description')} placeholder="Who the product is for" />
              </div>
              <div className="form-group">
                <label>Currencies *</label>
                <div className="check-row">
                  {['USD', 'ZiG'].map(cur => (
                    <label key={cur}><input type="checkbox" checked={form.currencies.includes(cur)} onChange={() => toggleList('currencies', cur)} /> {cur}</label>
                  ))}
                </div>
              </div>

              <h4 className="form-section-title">Amounts and Term</h4>
              {form.currencies.includes('USD') && (
                <div className="form-row">
                  {numberField('Minimum amount (USD)', 'min_amount_usd', { min: 0 })}
                  {numberField('Maximum amount (USD)', 'max_amount_usd', { min: 0 })}
                </div>
              )}
              {form.currencies.includes('ZiG') && (
                <div className="form-row">
                  {numberField('Minimum amount (ZiG)', 'min_amount_zig', { min: 0 })}
                  {numberField('Maximum amount (ZiG)', 'max_amount_zig', { min: 0 })}
                </div>
              )}
              <div className="form-row">
                {numberField('Minimum term (months) *', 'min_term', { min: 1, max: 120, required: true, step: 1 })}
                {numberField('Maximum term (months) *', 'max_term', { min: 1, max: 120, required: true, step: 1 })}
                {numberField('Usual term (months)', 'default_term', { min: 1, max: 120, step: 1 })}
              </div>

              <h4 className="form-section-title">Pricing</h4>
              <div className="form-row">
                {numberField('Interest rate (% p.a.) *', 'interest_rate', { min: 0, max: 100, required: true })}
                {numberField('Lowest rate allowed (%)', 'min_interest_rate', { min: 0, max: 100 })}
                {numberField('Highest rate allowed (%)', 'max_interest_rate', { min: 0, max: 100 })}
              </div>
              <div className="form-row">
                {numberField('Admin fee (% of amount) *', 'admin_fee_rate', { min: 0, max: 50, required: true })}
                {numberField('Penalty (% per month) *', 'penalty_rate', { min: 0, max: 100, required: true })}
                {numberField('Penalty grace (days)', 'penalty_grace_days', { min: 0, max: 90, step: 1 })}
                {numberField('Default after (days) *', 'default_days', { min: 1, max: 365, required: true, step: 1 })}
              </div>

              <h4 className="form-section-title">Eligibility</h4>
              <div className="form-row">
                <div className="form-group">
                  <label>Who can apply *</label>
                  <div className="check-row">
                    {EMPLOYMENT.map(e => (
                      <label key={e}><input type="checkbox" checked={form.eligible_employment.includes(e)} onChange={() => toggleList('eligible_employment', e)} /> {e}</label>
                    ))}
                  </div>
                </div>
                {numberField('Max instalment (% of net salary)', 'max_salary_share', { min: 0, max: 100 })}
              </div>
              {editing !== 'new' && editing.open_loans > 0 && (
                <p className="field-hint neutral">
                  Changes apply to new applications only. The {editing.open_loans} open loan(s) keep the terms they were given.
                </p>
              )}
              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={saving}>
                  {saving ? 'Saving...' : editing === 'new' ? 'Create Product' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default LoanProducts;
