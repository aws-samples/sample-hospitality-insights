import { useState, useEffect } from 'react';
import { listCognitoUsers, createCognitoUser, deleteCognitoUser, updateCognitoUser, type CognitoUser } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';

const GROUPS = ['Admin', 'PowerUser', 'RegularUser'];

const GROUP_COLORS: Record<string, string> = {
  Admin: '#7c3aed',
  PowerUser: '#0369a1',
  RegularUser: '#15803d',
};

function formatDate(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

export function UserManagement() {
  const [users, setUsers] = useState<CognitoUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Add user form
  const [showForm, setShowForm] = useState(false);
  const [email, setEmail] = useState('');
  const [name, setName] = useState('');
  const [customRole, setCustomRole] = useState('');
  const [group, setGroup] = useState('RegularUser');
  const [saving, setSaving] = useState(false);

  // Edit user
  const [editingUser, setEditingUser] = useState<CognitoUser | null>(null);
  const [editName, setEditName] = useState('');
  const [editCustomRole, setEditCustomRole] = useState('');
  const [editGroup, setEditGroup] = useState('');
  const [editSaving, setEditSaving] = useState(false);
  const requireAdmin = useAdminGuard(setError);

  // Pagination & search
  const PAGE_SIZE = 10;
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const filteredUsers = search
    ? users.filter(u => {
        const q = search.toLowerCase();
        return u.name?.toLowerCase().includes(q)
          || u.email?.toLowerCase().includes(q)
          || u.customRole?.toLowerCase().includes(q)
          || u.groups.some(g => g.toLowerCase().includes(q));
      })
    : users;
  const totalPages = Math.max(1, Math.ceil(filteredUsers.length / PAGE_SIZE));
  const paginatedUsers = filteredUsers.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  useEffect(() => { load(); }, []);

  const load = async () => {
    try {
      setLoading(true);
      setUsers(await listCognitoUsers());
      setCurrentPage(1);
      setError(null);
    } catch (e: any) {
      setError(e.message || 'Failed to load users');
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = async () => {
    if (!requireAdmin()) return;
    if (!email.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await createCognitoUser(email.trim(), group, name.trim() || undefined, customRole.trim() || undefined);
      setSuccess(`User ${email.trim()} created. They will receive an email with a temporary password.`);
      setEmail('');
      setName('');
      setCustomRole('');
      setGroup('RegularUser');
      setShowForm(false);
      await load();
    } catch (e: any) {
      setError(e.message || 'Failed to create user');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (user: CognitoUser) => {
    if (!requireAdmin()) return;
    if (!confirm(`Delete user ${user.email}? This cannot be undone.`)) return;
    try {
      await deleteCognitoUser(user.username);
      setSuccess(`User ${user.email} deleted.`);
      await load();
    } catch (e: any) {
      setError(e.message || 'Failed to delete user');
    }
  };

  const openEdit = (user: CognitoUser) => {
    if (!requireAdmin()) return;
    setEditingUser(user);
    setEditName(user.name);
    setEditCustomRole(user.customRole);
    setEditGroup(user.groups[0] ?? 'RegularUser');
    setError(null);
  };

  const handleEdit = async () => {
    if (!requireAdmin()) return;
    if (!editingUser) return;
    setEditSaving(true);
    setError(null);
    try {
      await updateCognitoUser(editingUser.username, {
        name: editName,
        customRole: editCustomRole,
        group: editGroup,
      });
      setSuccess(`User ${editingUser.email} updated.`);
      setEditingUser(null);
      await load();
    } catch (e: any) {
      setError(e.message || 'Failed to update user');
    } finally {
      setEditSaving(false);
    }
  };

  return (
    <div className="um-section">
      <div className="section-header">
        <h2>User Management ({users.length})</h2>
        <button className="btn-primary" onClick={() => { setShowForm(!showForm); setError(null); }}>
          {showForm ? 'Cancel' : '+ Add User'}
        </button>
      </div>

      {error && (
        <div className="error-message">
          {error}
          <button onClick={() => setError(null)}>×</button>
        </div>
      )}

      {success && (
        <div className="um-success">
          {success}
          <button onClick={() => setSuccess(null)}>×</button>
        </div>
      )}

      {showForm && (
        <div className="um-add-form">
          <h3>Add New User</h3>
          <div className="um-form-row">
            <div className="form-group" style={{ flex: 2 }}>
              <label htmlFor="um-email">Email address *</label>
              <input
                id="um-email"
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="user@example.com"
              />
            </div>
            <div className="form-group" style={{ flex: 2 }}>
              <label htmlFor="um-name">Full name</label>
              <input
                id="um-name"
                type="text"
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="Jane Smith"
              />
            </div>
            <div className="form-group" style={{ flex: 2 }}>
              <label htmlFor="um-custom-role">Role / Title</label>
              <input
                id="um-custom-role"
                type="text"
                value={customRole}
                onChange={e => setCustomRole(e.target.value)}
                placeholder="e.g. General Manager"
              />
            </div>
            <div className="form-group" style={{ flex: 1 }}>
              <label htmlFor="um-group">Access group</label>
              <select id="um-group" value={group} onChange={e => setGroup(e.target.value)}>
                {GROUPS.map(g => <option key={g} value={g}>{g}</option>)}
              </select>
            </div>
            <div className="um-form-action">
              <button className="btn-save" onClick={handleAdd} disabled={saving || !email.trim()}>
                {saving ? 'Creating…' : 'Create User'}
              </button>
            </div>
          </div>
          <p className="um-hint">Cognito will send the user an email with a temporary password.</p>
        </div>
      )}

      {loading ? (
        <div className="loading-container"><div className="loading-spinner" /><p>Loading users…</p></div>
      ) : (
        <div className="um-table-wrap">
          <input
            type="text"
            className="um-search"
            placeholder="Search by name, email, role, or group…"
            value={search}
            onChange={e => { setSearch(e.target.value); setCurrentPage(1); }}
          />
          <table className="um-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role / Title</th>
                <th>Access Group</th>
                <th>Status</th>
                <th>Last Login</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filteredUsers.length === 0 && (
                <tr><td colSpan={7} className="um-empty">{search ? 'No users match your search.' : 'No users found.'}</td></tr>
              )}
              {paginatedUsers.map(u => (
                <tr key={u.username}>
                  <td className="um-email">{u.name || <span style={{ color: '#aaa' }}>—</span>}</td>
                  <td className="um-date">{u.email || u.username}</td>
                  <td>{u.customRole || <span style={{ color: '#aaa' }}>—</span>}</td>
                  <td>
                    <div className="um-groups">
                      {u.groups.length === 0
                        ? <span className="um-badge" style={{ background: '#e5e7eb', color: '#6b7280' }}>No group</span>
                        : u.groups.map(g => (
                          <span key={g} className="um-badge" style={{ background: GROUP_COLORS[g] ?? '#6b7280' }}>
                            {g}
                          </span>
                        ))
                      }
                    </div>
                  </td>
                  <td>
                    <span className={`um-status ${u.enabled ? 'um-status-active' : 'um-status-disabled'}`}>
                      {u.status === 'FORCE_CHANGE_PASSWORD' ? 'Pending' : u.enabled ? 'Active' : 'Disabled'}
                    </span>
                  </td>
                  <td className="um-date">{formatDate(u.lastLogin)}</td>
                  <td>
                    <button className="btn-edit" style={{ marginRight: '0.4rem' }} onClick={() => openEdit(u)}>Edit</button>
                    <button className="btn-delete" onClick={() => handleDelete(u)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {totalPages > 1 && (
            <div className="um-pagination">
              <button
                className="um-page-btn"
                disabled={currentPage === 1}
                onClick={() => setCurrentPage(p => p - 1)}
              >
                ← Prev
              </button>
              <span className="um-page-info">
                Page {currentPage} of {totalPages}
              </span>
              <button
                className="um-page-btn"
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage(p => p + 1)}
              >
                Next →
              </button>
            </div>
          )}
        </div>
      )}

      {/* Edit User Modal */}
      {editingUser && (
        <div className="modal-overlay" onClick={() => setEditingUser(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Edit User</h3>
              <button className="modal-close" onClick={() => setEditingUser(null)}>×</button>
            </div>
            <div className="modal-body">
              <p style={{ margin: '0 0 1rem', color: '#666', fontSize: '0.9rem' }}>{editingUser.email}</p>
              <div className="form-group">
                <label htmlFor="edit-name">Full name</label>
                <input
                  id="edit-name"
                  type="text"
                  value={editName}
                  onChange={e => setEditName(e.target.value)}
                  placeholder="Jane Smith"
                />
              </div>
              <div className="form-group">
                <label htmlFor="edit-custom-role">Role / Title</label>
                <input
                  id="edit-custom-role"
                  type="text"
                  value={editCustomRole}
                  onChange={e => setEditCustomRole(e.target.value)}
                  placeholder="e.g. General Manager"
                />
              </div>
              <div className="form-group">
                <label htmlFor="edit-group">Access group</label>
                <select id="edit-group" value={editGroup} onChange={e => setEditGroup(e.target.value)}>
                  {GROUPS.map(g => <option key={g} value={g}>{g}</option>)}
                </select>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn-cancel" onClick={() => setEditingUser(null)}>Cancel</button>
              <button className="btn-save" onClick={handleEdit} disabled={editSaving}>
                {editSaving ? 'Saving…' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
