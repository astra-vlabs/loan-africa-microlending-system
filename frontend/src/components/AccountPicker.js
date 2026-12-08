import React, { useState, useRef, useMemo, useEffect } from 'react';
import { FiSearch, FiX } from 'react-icons/fi';

// Searchable account box: type any part of the code or name ("rent", "ecocash zig", "1122")
function AccountPicker({ accounts, value, onChange, placeholder = 'Type account name or code...' }) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(0);
  const listRef = useRef(null);
  const selected = accounts.find(a => a.code === value);

  const matches = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    const found = accounts.filter(a => {
      const text = `${a.code} ${a.name} ${a.currency === 'Multi' ? 'usd zig' : a.currency}`.toLowerCase();
      return words.every(w => text.includes(w));
    });
    // accounts whose code starts with what was typed come first
    if (words.length === 1 && /^\d+$/.test(words[0])) {
      found.sort((a, b) => (b.code.startsWith(words[0]) ? 1 : 0) - (a.code.startsWith(words[0]) ? 1 : 0));
    }
    return found.slice(0, 60);
  }, [accounts, query]);

  useEffect(() => {
    setHighlight(0);
  }, [query]);

  // keep the highlighted option visible while using the arrow keys
  useEffect(() => {
    const item = listRef.current?.children[highlight];
    if (item) item.scrollIntoView({ block: 'nearest' });
  }, [highlight]);

  const choose = (account) => {
    onChange(account.code);
    setQuery('');
    setOpen(false);
  };

  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setOpen(true);
      setHighlight(h => Math.min(h + 1, matches.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setHighlight(h => Math.max(h - 1, 0));
    } else if (e.key === 'Enter') {
      if (open && matches[highlight]) {
        e.preventDefault();
        choose(matches[highlight]);
      }
    } else if (e.key === 'Escape') {
      setOpen(false);
      setQuery('');
    }
  };

  const clear = () => {
    onChange('');
    setQuery('');
  };

  return (
    <div className="account-picker">
      <FiSearch className="ap-icon" size={14} />
      <input
        type="text"
        value={open ? query : selected ? `${selected.code} ${selected.name}` : ''}
        placeholder={selected ? `${selected.code} ${selected.name}` : placeholder}
        onFocus={() => { setOpen(true); setQuery(''); }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
        onKeyDown={onKeyDown}
        title={selected ? `${selected.code} ${selected.name}` : ''}
      />
      {selected && !open && (
        <button type="button" className="ap-clear" onClick={clear} title="Clear"><FiX size={13} /></button>
      )}
      {open && (
        <ul className="ap-list" ref={listRef}>
          {matches.length === 0 && <li className="ap-empty">No account matches "{query}"</li>}
          {matches.map((a, i) => (
            <li
              key={a.code}
              className={`${i === highlight ? 'active' : ''} ${a.code === value ? 'chosen' : ''}`}
              onMouseDown={(e) => { e.preventDefault(); choose(a); }}
              onMouseEnter={() => setHighlight(i)}
            >
              <span className="ap-code">{a.code}</span>
              <span className="ap-name">{a.name}</span>
              <span className={`ccy-tag ${a.currency}`}>{a.currency === 'Multi' ? 'USD + ZiG' : a.currency}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default AccountPicker;
