import React, { useState, useEffect, useCallback } from 'react';
import { FiX, FiCheck, FiXCircle, FiArrowRight } from 'react-icons/fi';
import { transferAPI } from '../api';

const formatDate = (iso) => (iso ? new Date(iso).toLocaleDateString('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric'
}) : '—');

function CustomerTransfers({ onClose, onChanged }) {
  const [transfers, setTransfers] = useState([]);
  const [status, setStatus] = useState('pending');
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await transferAPI.list(status === 'all' ? '' : status);
      setTransfers(response.data.transfers || []);
    } catch (error) {
      console.error('Error loading transfers:', error);
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    load();
  }, [load]);

  const act = async (transfer, action) => {
    try {
      if (action === 'approve') {
        if (!window.confirm(
          `Move ${transfer.customer_name} from ${transfer.from_branch} to ${transfer.to_branch}? ` +
          'Their loans, payments and documents move with them.'
        )) return;
        await transferAPI.approve(transfer.transfer_id, '');
      } else if (action === 'reject') {
        const reason = window.prompt('Why is this transfer being rejected?');
        if (!reason) return;
        await transferAPI.reject(transfer.transfer_id, reason);
      } else {
        if (!window.confirm('Cancel this transfer request?')) return;
        await transferAPI.cancel(transfer.transfer_id);
      }
      load();
      onChanged && onChanged();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not update the transfer request.');
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Customer Transfers</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        <div className="sw-tabs transfer-tabs">
          {[['pending', 'Waiting for decision'], ['approved', 'Approved'], ['rejected', 'Rejected'], ['all', 'All']].map(([key, label]) => (
            <button key={key} className={`sw-tab ${status === key ? 'active' : ''}`} onClick={() => setStatus(key)}>{label}</button>
          ))}
        </div>

        {loading ? (
          <p className="docs-empty">Loading...</p>
        ) : transfers.length === 0 ? (
          <p className="docs-empty">No transfer requests here.</p>
        ) : (
          <div className="transfer-list">
            {transfers.map(t => (
              <div key={t.transfer_id} className={`transfer-card ${t.status}`}>
                <div className="transfer-main">
                  <strong>{t.customer_name}</strong>
                  <span className="sub">{t.national_id} · {t.customer_id}</span>
                  <div className="transfer-route">
                    {t.from_branch} <FiArrowRight size={14} /> <strong>{t.to_branch}</strong>
                  </div>
                  <div className="sub">
                    Requested by {t.requested_by} on {formatDate(t.created_at)}: "{t.reason}"
                  </div>
                  {t.decided_by && (
                    <div className="sub">
                      {t.status === 'approved' ? 'Approved' : t.status === 'rejected' ? 'Rejected' : 'Cancelled'} by {t.decided_by} on {formatDate(t.decided_at)}
                      {t.decision_notes ? `: "${t.decision_notes}"` : ''}
                    </div>
                  )}
                </div>
                <div className="transfer-actions">
                  <span className={`status-badge ${t.status === 'pending' ? 'pending' : t.status === 'approved' ? 'completed' : t.status === 'cancelled' ? 'cancelled' : 'rejected'}`}>
                    {t.status}
                  </span>
                  {t.can_decide && (
                    <>
                      <button className="btn-icon approve" onClick={() => act(t, 'approve')} title="Approve transfer">
                        <FiCheck size={18} />
                      </button>
                      <button className="btn-icon delete" onClick={() => act(t, 'reject')} title="Reject transfer">
                        <FiXCircle size={18} />
                      </button>
                    </>
                  )}
                  {t.can_cancel && !t.can_decide && (
                    <button className="btn-secondary small" onClick={() => act(t, 'cancel')}>Cancel request</button>
                  )}
                  {t.status === 'pending' && !t.can_decide && (
                    <span className="sub">waiting for {t.from_branch}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="modal-actions">
          <button className="btn-secondary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}

export default CustomerTransfers;
