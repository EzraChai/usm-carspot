import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getAdminSession,
  loginAdmin,
  logoutAdmin,
} from "../services/api";
import { AuthContext } from "./auth";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    getAdminSession()
      .then((session) => {
        if (active && session.authenticated) {
          setUser({ email: session.email });
        }
      })
      .catch(() => {
        if (active) {
          setUser(null);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  const signIn = useCallback(async (email, password) => {
    const session = await loginAdmin(email, password);
    setUser({ email: session.email });
  }, []);

  const signOut = useCallback(async () => {
    await logoutAdmin();
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, signIn, signOut }),
    [user, loading, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
