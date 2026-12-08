import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authAPI, TOKEN_KEY } from '../api';

const AuthContext = createContext(null);

const saveToken = (token) => {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch (e) {
    // storage not available - the user will need to log in again after a refresh
  }
};

const hasToken = () => {
  try {
    return !!localStorage.getItem(TOKEN_KEY);
  } catch (e) {
    return false;
  }
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [notice, setNotice] = useState('');

  // Restore the session after a page refresh
  useEffect(() => {
    if (!hasToken()) {
      setChecking(false);
      return;
    }
    authAPI.me()
      .then(response => setUser(response.data.user))
      .catch(() => saveToken(null))
      .finally(() => setChecking(false));
  }, []);

  // Session expired / account changed on the server
  useEffect(() => {
    const expired = () => {
      saveToken(null);
      setUser(current => {
        if (current) setNotice('Your session has ended. Please log in again.');
        return null;
      });
    };
    const passwordChange = () => setUser(current => (current ? { ...current, must_change_password: true } : current));
    window.addEventListener('auth:expired', expired);
    window.addEventListener('auth:password-change', passwordChange);
    return () => {
      window.removeEventListener('auth:expired', expired);
      window.removeEventListener('auth:password-change', passwordChange);
    };
  }, []);

  const signIn = useCallback((token, userData) => {
    saveToken(token);
    setNotice('');
    setUser(userData);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authAPI.logout();
    } catch (e) {
      // already signed out on the server
    }
    saveToken(null);
    setUser(null);
  }, []);

  const can = useCallback((permission) => !!user?.permissions?.includes(permission), [user]);

  return (
    <AuthContext.Provider value={{ user, checking, notice, signIn, logout, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
