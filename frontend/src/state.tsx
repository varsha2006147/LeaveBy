import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, saveUser, savedUser, type Routine, type User } from "./api";

type Ctx = {
  user: User | null;
  setUser: (u: User | null) => void;
  routines: Routine[] | null; // null = still loading
  reload: () => Promise<void>;
};

const AppContext = createContext<Ctx | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<User | null>(savedUser());
  const [routines, setRoutines] = useState<Routine[] | null>(null);

  const setUser = (u: User | null) => {
    saveUser(u);
    setUserState(u);
    setRoutines(null);
  };

  const reload = useCallback(async () => {
    if (!savedUser()) return;
    try {
      setRoutines(await api.routines());
    } catch (e) {
      // The saved user no longer exists on this server (e.g. fresh database): sign out.
      if ((e as { status?: number }).status === 401) {
        saveUser(null);
        setUserState(null);
      }
      setRoutines([]);
    }
  }, []);

  useEffect(() => {
    reload();
  }, [user, reload]);

  return <AppContext.Provider value={{ user, setUser, routines, reload }}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp outside AppProvider");
  return ctx;
}
