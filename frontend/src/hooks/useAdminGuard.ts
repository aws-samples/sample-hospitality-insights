import { getUserRole } from '../services/api';

/**
 * Returns a guard function. Call it at the top of any action handler —
 * if the user isn't Admin it sets an error message and returns false.
 *
 * Usage:
 *   const requireAdmin = useAdminGuard(setError);
 *   const handleDelete = () => { if (!requireAdmin()) return; ... };
 */
export function useAdminGuard(setError: (msg: string | null) => void) {
  return function requireAdmin(): boolean {
    if (getUserRole() !== 'Admin') {
      setError('You need to be an Admin to perform this action.');
      return false;
    }
    return true;
  };
}
