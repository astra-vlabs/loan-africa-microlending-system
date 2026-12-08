import React, { useState, useEffect, useCallback } from 'react';
import { FiX, FiRefreshCw } from 'react-icons/fi';
import { fxAPI } from '../api';
import '../styles/Payments.css';

const today = () => new Date().toISOString().slice(0, 10);
const formatDate = (iso) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

function ExchangeRates({ onClose, onSaved }) {
  const [rates, setRates] = useState([]);
  const [form, setForm] = useState({ rate_date: today(), zig_per_usd: '', source: 'RBZ interbank rate', notes: '' });
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await fxAPI.rates();
      setRates(response.data.rates || []);
    } catch (error) {
      console.error('Error loading rates:', error);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const save = async (e, confirm = false) => {
    if (e) e.preventDefault();
    setSaving(true);
    try {
      await fxAPI.setRate({ ...form, zig_per_usd: Number(form.zig_per_usd), confirm });
      setForm({ ...form, zig_per_usd: '', notes: '' });
      load();
      onSaved && onSaved();
    } catch (error) {
      const data = error.response?.data || {};
      if (data.code === 'CONFIRM_RATE') {
        if (window.confirm(`${data.error}\n\nSave this rate anyway?`)) {
          setSaving(false);
          save(null, true);
          return;
        }
      } else {
        alert(data.error || 'Could not save the rate.');
      }
    } finally {
      setSaving(false);
    }
  };

  const latest = rates[0];
  const existing = rates.find(r => r.rate_date === form.rate_date);
  const value = Number(form.zig_per_usd);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>USD / ZiG Exchange Rate</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        <div className="fx-current">
          {latest ? (
            <>
              <span>Current rate</span>
              <strong>1 USD = {latest.zig_per_usd} ZiG</strong>
              <small>
                Since {formatDate(latest.rate_date)} · entered by {latest.entered_by || '—'}
                {latest.rate_date !== today() && <b className="fx-stale"> · not yet updated today</b>}
              </small>
            </>
          ) : (
            <strong>No rate has been entered yet</strong>
          )}
        </div>

        <form onSubmit={save} className="modal-form">
          <div className="form-row">
            <div className="form-group">
              <label>Date *</label>
              <input type="date" max={today()} value={form.rate_date} onChange={update('rate_date')} required />
            </div>
            <div className="form-group">
              <label>ZiG for 1 USD *</label>
              <input
                type="number"
                min="0.000001"
                step="any"
                value={form.zig_per_usd}
                onChange={update('zig_per_usd')}
                placeholder={latest ? String(latest.zig_per_usd) : 'e.g. 26.85'}
                required
              />
            </div>
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Source</label>
              <input type="text" value={form.source} onChange={update('source')} />
            </div>
            <div className="form-group">
              <label>Notes</label>
              <input type="text" value={form.notes} onChange={update('notes')} />
            </div>
          </div>
          {value > 0 && (
            <p className="field-hint neutral">
              USD 100 = ZiG {(100 * value).toLocaleString(undefined, { maximumFractionDigits: 2 })} ·
              ZiG 1,000 = USD {(1000 / value).toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </p>
          )}
          {existing && (
            <p className="field-hint">
              A rate of {existing.zig_per_usd} is already saved for this date. Saving replaces it (the change is logged).
            </p>
          )}
          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>Close</button>
            <button type="submit" className="btn-primary" disabled={saving}>{saving ? 'Saving...' : 'Save Rate'}</button>
          </div>
        </form>

        <div className="fx-history-head">
          <h4>History</h4>
          <button className="btn-icon" onClick={load} title="Refresh"><FiRefreshCw size={16} /></button>
        </div>
        <div className="fx-history">
          <table className="loans-table">
            <thead><tr><th>Date</th><th>ZiG per USD</th><th>Source</th><th>Entered By</th></tr></thead>
            <tbody>
              {rates.length === 0 && <tr><td colSpan="4" className="empty-row">No rates yet.</td></tr>}
              {rates.map(r => (
                <tr key={r.rate_id}>
                  <td>{formatDate(r.rate_date)}</td>
                  <td><strong>{r.zig_per_usd}</strong></td>
                  <td>{r.source || '—'}{r.notes && <div className="sub">{r.notes}</div>}</td>
                  <td>{r.entered_by || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export default ExchangeRates;
