import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  FiUpload, FiCamera, FiCheckCircle, FiAlertCircle, FiFileText,
  FiDownload, FiExternalLink, FiCheck, FiXCircle, FiTrash2, FiX
} from 'react-icons/fi';
import { customerAPI, documentAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import '../styles/CustomerDocuments.css';

// Must match REQUIRED_DOCUMENT_TYPES in the backend
export const REQUIRED_DOCUMENT_TYPES = ['Client photo', 'Client holding ID', 'National ID - front', 'Payslip'];

const FALLBACK_TYPES = [
  'Client photo', 'Client holding ID', 'National ID - front', 'National ID - back', 'Payslip',
  'Bank statement', 'Proof of residence', 'Employment confirmation letter',
  'Signed application form', 'Signed loan agreement', 'Other'
];

const emptyUpload = { document_type: 'Client photo', document_number: '', expiry_date: '', notes: '' };

const formatSize = (bytes) => {
  if (!bytes) return '';
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
};

// ---------------------------------------------------------------------------
// Webcam capture (works on localhost and https)
// ---------------------------------------------------------------------------
function WebcamCapture({ onCapture, onCancel }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    navigator.mediaDevices?.getUserMedia({ video: { width: 1280, height: 720 } })
      .then(stream => {
        if (cancelled) { stream.getTracks().forEach(t => t.stop()); return; }
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch(() => setError('Could not open the camera. Check that a webcam is connected and that the browser has permission to use it.'));
    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach(t => t.stop());
    };
  }, []);

  const takePhoto = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);
    canvas.toBlob(blob => {
      if (blob) onCapture(new File([blob], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' }));
    }, 'image/jpeg', 0.9);
  };

  return (
    <div className="webcam-box">
      {error ? <p className="docs-error">{error}</p> : <video ref={videoRef} autoPlay playsInline muted />}
      <div className="webcam-actions">
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
        {!error && (
          <button type="button" className="btn-primary" onClick={takePhoto}>
            <FiCamera size={16} /> Take Photo
          </button>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Documents panel for one customer
// ---------------------------------------------------------------------------
function CustomerDocuments({ customer, onClose, onChanged }) {
  const [documents, setDocuments] = useState([]);
  const [types, setTypes] = useState(FALLBACK_TYPES);
  const [missing, setMissing] = useState(REQUIRED_DOCUMENT_TYPES);
  const [loading, setLoading] = useState(true);
  const [upload, setUpload] = useState(emptyUpload);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [showCamera, setShowCamera] = useState(false);
  const [uploading, setUploading] = useState(false);
  const { user, can } = useAuth();
  const canUpload = can('documents.upload');
  const canVerify = can('documents.verify');
  const fileInputRef = useRef(null);

  const customerId = customer.customer_id;
  const name = customer.name || `${customer.first_name || ''} ${customer.last_name || ''}`.trim();

  const loadDocuments = useCallback(async () => {
    try {
      const response = await customerAPI.listDocuments(customerId);
      setDocuments(response.data.documents || []);
      setMissing(response.data.missing_required || []);
    } catch (error) {
      console.error('Error loading documents:', error);
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => {
    loadDocuments();
    documentAPI.getTypes()
      .then(response => setTypes(response.data.types || FALLBACK_TYPES))
      .catch(() => setTypes(FALLBACK_TYPES));
  }, [loadDocuments]);

  // Show a preview of the chosen photo
  useEffect(() => {
    if (!file || !file.type.startsWith('image/')) {
      setPreview(null);
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const chooseFile = (chosen) => {
    setFile(chosen);
    setShowCamera(false);
  };

  const resetUpload = () => {
    setFile(null);
    setUpload({ ...emptyUpload, document_type: upload.document_type });
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      alert('Please choose a file or take a photo first.');
      return;
    }
    const data = new FormData();
    data.append('file', file);
    Object.entries(upload).forEach(([key, value]) => data.append(key, value));

    setUploading(true);
    try {
      await customerAPI.uploadDocument(customerId, data);
      resetUpload();
      await loadDocuments();
      onChanged && onChanged();
    } catch (error) {
      console.error('Upload failed:', error);
      alert(error.response?.data?.error || 'Upload failed. Please try again.');
    } finally {
      setUploading(false);
    }
  };

  const setStatus = async (doc, status) => {
    let notes = doc.notes || '';
    if (status === 'rejected') {
      const reason = window.prompt('Why is this document being rejected?');
      if (!reason) return;
      notes = reason;
    }
    try {
      await documentAPI.verify(doc.document_id, { status, notes });
      await loadDocuments();
      onChanged && onChanged();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not update the document.');
    }
  };

  const removeDocument = async (doc) => {
    if (!window.confirm(`Delete this ${doc.document_type.toLowerCase()}?`)) return;
    try {
      await documentAPI.remove(doc.document_id);
      await loadDocuments();
      onChanged && onChanged();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not delete the document.');
    }
  };

  const needsNumber = ['National ID - front', 'National ID - back'].includes(upload.document_type);
  const verifiedTypes = new Set(documents.filter(d => d.status === 'verified').map(d => d.document_type));

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Documents - {name}</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        {/* Required documents checklist */}
        <div className="docs-checklist">
          <h4>Required for a loan application</h4>
          <div className="docs-checklist-items">
            {REQUIRED_DOCUMENT_TYPES.map(type => {
              const present = !missing.includes(type);
              const verified = verifiedTypes.has(type);
              return (
                <span key={type} className={`docs-check ${verified ? 'verified' : present ? 'present' : 'missing'}`}>
                  {present ? <FiCheckCircle size={15} /> : <FiAlertCircle size={15} />}
                  {type}
                  <small>{verified ? 'verified' : present ? 'uploaded' : 'missing'}</small>
                </span>
              );
            })}
          </div>
        </div>

        {/* Upload */}
        {canUpload && (
        <form onSubmit={handleUpload} className="modal-form docs-upload">
          <h4 className="form-section-title">Add a Document</h4>
          <div className="form-row">
            <div className="form-group">
              <label>Document Type *</label>
              <select
                value={upload.document_type}
                onChange={(e) => setUpload({ ...upload, document_type: e.target.value })}
              >
                {types.map(type => (
                  <option key={type} value={type}>
                    {type}{REQUIRED_DOCUMENT_TYPES.includes(type) ? ' (required)' : ''}
                  </option>
                ))}
              </select>
            </div>
            {needsNumber && (
              <div className="form-group">
                <label>ID Number</label>
                <input
                  type="text"
                  value={upload.document_number}
                  placeholder={customer.national_id || ''}
                  onChange={(e) => setUpload({ ...upload, document_number: e.target.value })}
                />
              </div>
            )}
            {upload.document_type === 'Payslip' && (
              <div className="form-group">
                <label>Payslip Month</label>
                <input
                  type="text"
                  placeholder="e.g. August 2026"
                  value={upload.notes}
                  onChange={(e) => setUpload({ ...upload, notes: e.target.value })}
                />
              </div>
            )}
          </div>

          {showCamera ? (
            <WebcamCapture onCapture={chooseFile} onCancel={() => setShowCamera(false)} />
          ) : (
            <div className="docs-picker">
              <label className="docs-drop">
                <FiUpload size={22} />
                <span>{file ? file.name : 'Click to choose a photo or PDF (max 10 MB)'}</span>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp,application/pdf"
                  onChange={(e) => chooseFile(e.target.files[0] || null)}
                />
              </label>
              <button type="button" className="btn-secondary" onClick={() => setShowCamera(true)}>
                <FiCamera size={16} /> Use Webcam
              </button>
            </div>
          )}

          {file && (
            <div className="docs-selected">
              {preview
                ? <img src={preview} alt="Selected" />
                : <div className="docs-pdf-icon"><FiFileText size={32} /></div>}
              <div>
                <strong>{file.name}</strong>
                <span>{formatSize(file.size)}</span>
              </div>
              <button type="button" className="btn-secondary" onClick={resetUpload}>Remove</button>
              <button type="submit" className="btn-primary" disabled={uploading}>
                <FiUpload size={16} /> {uploading ? 'Uploading...' : 'Upload'}
              </button>
            </div>
          )}
        </form>
        )}

        {/* Uploaded documents */}
        <div className="docs-list-header">
          <h4 className="form-section-title">Uploaded Documents ({documents.length})</h4>
          {canVerify && (
            <span className="docs-staff">Checking as: <strong>{user.full_name}</strong></span>
          )}
        </div>

        {loading ? (
          <p className="docs-empty">Loading documents...</p>
        ) : documents.length === 0 ? (
          <p className="docs-empty">No documents uploaded yet.</p>
        ) : (
          <div className="docs-grid">
            {documents.map(doc => (
              <div key={doc.document_id} className={`docs-card ${doc.status}`}>
                <a
                  href={documentAPI.fileUrl(doc.document_id)}
                  target="_blank"
                  rel="noreferrer"
                  className="docs-thumb"
                  title="Open full size"
                >
                  {doc.is_image
                    ? <img src={documentAPI.fileUrl(doc.document_id)} alt={doc.document_type} />
                    : <div className="docs-pdf-icon"><FiFileText size={40} /><span>PDF</span></div>}
                </a>
                <div className="docs-card-body">
                  <strong>{doc.document_type}</strong>
                  <span className={`status-badge ${doc.status}`}>{doc.status}</span>
                  {doc.document_number && <small>No. {doc.document_number}</small>}
                  {doc.notes && <small>{doc.notes}</small>}
                  <small>
                    Uploaded {doc.uploaded_at?.slice(0, 10)} · {formatSize(doc.file_size)}
                  </small>
                  {doc.uploaded_by && <small>Uploaded by {doc.uploaded_by}</small>}
                  {doc.verified_by && (
                    <small>{doc.status === 'verified' ? 'Verified' : 'Checked'} by {doc.verified_by}</small>
                  )}
                </div>
                <div className="docs-card-actions">
                  <a className="btn-icon" href={documentAPI.fileUrl(doc.document_id)} target="_blank" rel="noreferrer" title="Open">
                    <FiExternalLink size={16} />
                  </a>
                  <a className="btn-icon" href={documentAPI.fileUrl(doc.document_id, true)} title="Download">
                    <FiDownload size={16} />
                  </a>
                  {canVerify && doc.status !== 'verified' && (
                    <button className="btn-icon approve" onClick={() => setStatus(doc, 'verified')} title="Mark as verified">
                      <FiCheck size={16} />
                    </button>
                  )}
                  {canVerify && doc.status !== 'rejected' && (
                    <button className="btn-icon delete" onClick={() => setStatus(doc, 'rejected')} title="Reject">
                      <FiXCircle size={16} />
                    </button>
                  )}
                  {canUpload && doc.status !== 'verified' && (
                    <button className="btn-icon delete" onClick={() => removeDocument(doc)} title="Delete">
                      <FiTrash2 size={16} />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="modal-actions">
          <button onClick={onClose} className="btn-secondary">Close</button>
        </div>
      </div>
    </div>
  );
}

export default CustomerDocuments;
