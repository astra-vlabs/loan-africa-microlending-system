import React, { useState } from 'react';
import { FiX, FiDownload, FiUpload, FiCheckCircle, FiAlertCircle, FiFileText } from 'react-icons/fi';
import { adminAPI } from '../api';

const ROLE_HELP = [
  ['Administrator', 'Admin'],
  ['Operations Manager', 'Ops Manager, OM'],
  ['Branch Manager', 'BM, Manager'],
  ['Loan Officer', 'LO, Loans Officer'],
  ['Finance Officer', 'FO, Cashier']
];

const toCSV = (header, rows) => {
  const escape = (value) => {
    const text = value === null || value === undefined ? '' : String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return '\ufeff' + [header, ...rows].map(row => row.map(escape).join(',')).join('\r\n');
};

const download = (filename, content) => {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};

function ImportStaff({ branches, onClose, onImported }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showOnly, setShowOnly] = useState('all');

  const realBranches = branches.filter(b => b.is_active && !b.is_all_branches);
  const allBranch = branches.find(b => b.is_all_branches);

  const downloadTemplate = () => {
    const first = realBranches[0]?.name || 'Harare';
    const second = realBranches[1]?.name || first;
    download('staff_import_template.csv', toCSV(
      ['Full Name', 'Username', 'Role', 'Branch', 'Email', 'Phone'],
      [
        ['Tendai Moyo', '', 'Loan Officer', first, 'tendai.moyo@example.com', '0771234567'],
        ['Rudo Chikore', '', 'Branch Manager', second, '', '0772345678'],
        ['Farai Dube', 'f.dube', 'Operations Manager', allBranch?.name || 'ALL', '', '']
      ]
    ));
  };

  const downloadBranchList = () => {
    download('branch_list.csv', toCSV(
      ['Branch Name', 'Branch Code', 'Notes'],
      branches.filter(b => b.is_active).map(b => [b.name, b.code, b.is_all_branches ? 'Sees all branches' : ''])
    ));
  };

  const check = async (chosen) => {
    setFile(chosen);
    setPreview(null);
    if (!chosen) return;
    setBusy(true);
    try {
      const response = await adminAPI.importUsers(chosen, false);
      setPreview(response.data);
      setShowOnly(response.data.summary.invalid ? 'problems' : 'all');
    } catch (error) {
      alert(error.response?.data?.error || 'Could not read the file.');
      setFile(null);
    } finally {
      setBusy(false);
    }
  };

  const confirmImport = async () => {
    const { valid, invalid } = preview.summary;
    const message = invalid
      ? `Create ${valid} staff account(s)? The ${invalid} row(s) with problems will be skipped.`
      : `Create ${valid} staff account(s)?`;
    if (!window.confirm(message)) return;
    setBusy(true);
    try {
      const response = await adminAPI.importUsers(file, true);
      setResult(response.data);
      onImported && onImported();
    } catch (error) {
      alert(error.response?.data?.error || 'The import failed. Nothing was saved.');
    } finally {
      setBusy(false);
    }
  };

  const downloadLogins = () => {
    download(`staff_login_details_${new Date().toISOString().slice(0, 10)}.csv`, toCSV(
      ['Full Name', 'Username', 'Temporary Password', 'Role', 'Branch'],
      result.created.map(c => [c.full_name, c.username, c.temporary_password, c.role, c.branch])
    ));
  };

  const rows = preview?.rows || [];
  const visibleRows = showOnly === 'problems' ? rows.filter(r => !r.ok) : rows;

  return (
    <div className="modal-overlay" onClick={result ? undefined : onClose}>
      <div className="modal modal-wide import-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Import Staff from Excel</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        {/* ---- Step 3: done ---- */}
        {result && (
          <>
            <div className="import-done">
              <FiCheckCircle size={40} />
              <h2>{result.summary.created} staff account(s) created</h2>
              {result.summary.invalid > 0 && <p>{result.summary.invalid} row(s) with problems were skipped.</p>}
            </div>
            <p className="repayment-warning docs-missing-warning">
              Download the login details now. The temporary passwords are shown only this once.
              Keep the file safe and give each person their own details. Delete the file afterwards.
            </p>
            <div className="import-table-wrap">
              <table className="loans-table">
                <thead><tr><th>Name</th><th>Username</th><th>Temporary Password</th><th>Role</th><th>Branch</th></tr></thead>
                <tbody>
                  {result.created.map(c => (
                    <tr key={c.username}>
                      <td className="customer-name">{c.full_name}</td>
                      <td>{c.username}</td>
                      <td className="mono">{c.temporary_password}</td>
                      <td>{c.role}</td>
                      <td>{c.branch}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="modal-actions">
              <button className="btn-primary" onClick={downloadLogins}><FiDownload size={16} /> Download Login Details</button>
              <button className="btn-secondary" onClick={onClose}>Close</button>
            </div>
          </>
        )}

        {/* ---- Step 1: instructions and file ---- */}
        {!result && (
          <>
            <div className="import-steps">
              <div>
                <strong>1. Get the template</strong>
                <p>One row per staff member. Full Name, Role and Branch are required. Leave Username empty and
                  the system will create one (e.g. Tendai Moyo becomes t.moyo).</p>
                <div className="import-buttons">
                  <button className="btn-secondary" onClick={downloadTemplate}><FiDownload size={15} /> Template</button>
                  <button className="btn-secondary" onClick={downloadBranchList}><FiDownload size={15} /> Branch list</button>
                </div>
              </div>
              <div>
                <strong>2. Roles you can use</strong>
                <ul className="import-roles">
                  {ROLE_HELP.map(([role, short]) => <li key={role}><b>{role}</b> <span>({short})</span></li>)}
                </ul>
                <p className="import-hint">Branch: the branch name or code. Use <b>{allBranch?.name || 'ALL'}</b> for
                  staff who see every branch.</p>
              </div>
              <div>
                <strong>3. Upload the file</strong>
                <p>Excel (.xlsx) or CSV. Nothing is saved until you confirm.</p>
                <label className="docs-drop import-drop">
                  <FiUpload size={20} />
                  <span>{busy && !preview ? 'Checking...' : file ? file.name : 'Choose file'}</span>
                  <input
                    type="file"
                    accept=".csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
                    onChange={(e) => { check(e.target.files[0] || null); e.target.value = ''; }}
                  />
                </label>
              </div>
            </div>

            {/* ---- Step 2: preview ---- */}
            {preview && (
              <>
                <div className="import-summary">
                  <span><FiFileText /> {preview.summary.total} row(s) in the file</span>
                  <span className="ok"><FiCheckCircle /> {preview.summary.valid} ready</span>
                  {preview.summary.invalid > 0 && (
                    <span className="bad"><FiAlertCircle /> {preview.summary.invalid} with problems</span>
                  )}
                  <select value={showOnly} onChange={(e) => setShowOnly(e.target.value)}>
                    <option value="all">Show all rows</option>
                    <option value="problems">Show problems only</option>
                  </select>
                </div>
                <div className="import-table-wrap">
                  <table className="loans-table">
                    <thead>
                      <tr><th>Row</th><th>Name</th><th>Username</th><th>Role</th><th>Branch</th><th>Check</th></tr>
                    </thead>
                    <tbody>
                      {visibleRows.map(r => (
                        <tr key={r.row} className={r.ok ? '' : 'row-problem'}>
                          <td>{r.row}</td>
                          <td className="customer-name">
                            {r.full_name || '—'}
                            {(r.email || r.phone) && <div className="sub">{[r.email, r.phone].filter(Boolean).join(' · ')}</div>}
                          </td>
                          <td>{r.username || '—'}</td>
                          <td>{r.role || '—'}</td>
                          <td>{r.branch || '—'}</td>
                          <td>
                            {r.ok
                              ? <span className="import-ok"><FiCheckCircle /> Ready</span>
                              : r.errors.map(e => <div key={e} className="import-error">{e}</div>)}
                            {r.warnings.map(w => <div key={w} className="sub">{w}</div>)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {preview.summary.invalid > 0 && (
                  <p className="field-hint neutral">
                    Fix the problems in your file and upload it again, or import the ready rows now and add the rest later.
                  </p>
                )}
              </>
            )}

            <div className="modal-actions">
              <button className="btn-secondary" onClick={onClose}>Cancel</button>
              <button
                className="btn-primary"
                disabled={!preview || !preview.summary.valid || busy}
                onClick={confirmImport}
              >
                {busy && preview ? 'Importing...' : `Import ${preview?.summary.valid || 0} Staff`}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default ImportStaff;
