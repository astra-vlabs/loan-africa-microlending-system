import React, { useEffect, useState, useCallback } from 'react';
import { aiAPI } from '../../api';
import TelemetryCard from './TelemetryCard';
import FinancialHealth from './FinancialHealth';
import { Loading } from './ui';
import { errorText } from './format';
import '../../styles/ai.css';

// Customer view: read-only MNO telemetry plus the client's financial health (score, drivers, tips).
function CustomerAIInsights({ customer, canFetch }) {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setError('');
    aiAPI.health(customer.customer_id).then(r => setHealth(r.data)).catch(err => setError(errorText(err, 'Could not compute financial health')));
  }, [customer.customer_id]);

  useEffect(() => { load(); }, [load]);

  return (
    <div className="sw-stack" style={{ gap: 16 }}>
      <section className="sw-card">
        <div className="sw-card-head">
          <div>
            <h3 className="sw-card-title">Financial health</h3>
            <p className="sw-card-sub">AI-Credit view of this client{health ? ` · based on ${health.basis.toLowerCase()}` : ''}</p>
          </div>
        </div>
        {error ? <div className="sw-callout sw-callout-critical">{error}</div>
          : health ? <FinancialHealth health={health} /> : <Loading label="Scoring" />}
      </section>
      <TelemetryCard customerId={customer.customer_id} telemetry={health?.telemetry} canFetch={canFetch} onFetched={load} />
    </div>
  );
}

export default CustomerAIInsights;
