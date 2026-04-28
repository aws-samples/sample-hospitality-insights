import { useState, useEffect } from 'react';
import { DndContext, DragEndEvent, DragOverlay, closestCorners, PointerSensor, useSensor, useSensors } from '@dnd-kit/core';
import { listActions, updateAction, deleteAction, type Action } from '../services/api';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import './Actions.css';

interface Note {
  id: string;
  text: string;
  createdAt: number;
  createdBy: string;
}

export function Actions() {
  const [actions, setActions] = useState<Action[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [error, setError] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [showNotesModal, setShowNotesModal] = useState(false);
  const [selectedAction, setSelectedAction] = useState<Action | null>(null);
  const [newNote, setNewNote] = useState('');
  const [addingNote, setAddingNote] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [editingAction, setEditingAction] = useState<Action | null>(null);
  const [editForm, setEditForm] = useState({ title: '', description: '', assignedTo: '', dueDate: '' });
  const [saving, setSaving] = useState(false);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    })
  );

  useEffect(() => {
    loadActions();
  }, [statusFilter]);

  const loadActions = async () => {
    try {
      setLoading(true);
      const filter = statusFilter === 'all' ? undefined : statusFilter;
      const data = await listActions(filter);
      setActions(data);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to load actions');
    } finally {
      setLoading(false);
    }
  };

  const handleDragStart = (event: any) => {
    setActiveId(event.active.id);
  };

  const handleDragEnd = async (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveId(null);

    if (!over) return;

    const actionId = active.id as string;
    const newStatus = over.id as string;

    // Find the action being dragged
    const action = actions.find(a => a.actionId === actionId);
    if (!action || action.status === newStatus) return;

    try {
      await updateAction(actionId, { status: newStatus as any });
      await loadActions();
    } catch (err: any) {
      setError(err.message || 'Failed to update action');
    }
  };

  const handleDelete = async (actionId: string) => {
    if (!confirm('Are you sure you want to delete this action?')) return;
    
    try {
      await deleteAction(actionId);
      await loadActions();
    } catch (err: any) {
      setError(err.message || 'Failed to delete action');
    }
  };

  const handleShowNotes = (action: Action) => {
    setSelectedAction(action);
    setShowNotesModal(true);
    setNewNote('');
  };

  const handleShowEdit = (action: Action) => {
    setEditingAction(action);
    setEditForm({
      title: action.title,
      description: action.description || '',
      assignedTo: action.assignedTo || '',
      dueDate: (() => { try { const ts = typeof action.dueDate === 'string' ? parseInt(action.dueDate) : action.dueDate; const d = new Date(ts); return isNaN(d.getTime()) ? '' : d.toISOString().split('T')[0]; } catch { return ''; } })()
    });
    setShowEditModal(true);
  };

  const handleSaveEdit = async () => {
    if (!editingAction || !editForm.title.trim()) return;
    setSaving(true);
    try {
      await updateAction(editingAction.actionId, {
        title: editForm.title.trim(),
        description: editForm.description.trim(),
        assignedTo: editForm.assignedTo.trim(),
        dueDate: editForm.dueDate ? new Date(editForm.dueDate).getTime() : editingAction.dueDate
      });
      setShowEditModal(false);
      setEditingAction(null);
      await loadActions();
    } catch (err: any) {
      setError(err.message || 'Failed to save changes');
    } finally {
      setSaving(false);
    }
  };

  const handleAddNote = async () => {
    if (!selectedAction || !newNote.trim()) return;

    setAddingNote(true);
    try {
      const notes = selectedAction.notes || [];
      const newNoteObj: Note = {
        id: Date.now().toString(),
        text: newNote.trim(),
        createdAt: Date.now(),
        createdBy: 'Current User' // You can replace this with actual user info
      };

      await updateAction(selectedAction.actionId, {
        notes: [...notes, newNoteObj]
      });

      setNewNote('');
      await loadActions();
      
      // Close the modal after successfully adding the note
      setShowNotesModal(false);
      setSelectedAction(null);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to add note');
    } finally {
      setAddingNote(false);
    }
  };

  const formatDate = (timestamp: number | string) => {
    if (!timestamp) return 'No date';
    const ts = typeof timestamp === 'string' ? parseInt(timestamp) : timestamp;
    if (isNaN(ts)) return 'Invalid date';
    return new Date(ts).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  };

  const formatDateTime = (timestamp: number | string) => {
    if (!timestamp) return 'No date';
    const ts = typeof timestamp === 'string' ? parseInt(timestamp) : timestamp;
    if (isNaN(ts)) return 'Invalid date';
    return new Date(ts).toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const isOverdue = (dueDate: number, status: string) => {
    return status !== 'completed' && dueDate < Date.now();
  };

  const pendingActions = actions.filter(a => a.status === 'pending');
  const inProgressActions = actions.filter(a => a.status === 'in-progress');
  const completedActions = actions.filter(a => a.status === 'completed');

  const ActionCard = ({ action }: { action: Action }) => {
    const overdue = isOverdue(action.dueDate, action.status);

    const stopDrag = (e: React.MouseEvent) => {
      e.stopPropagation();
    };

    return (
      <div
        className={`action-card ${overdue ? 'overdue' : ''}`}
        onDragStart={(e) => {
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData('text/plain', action.actionId);
          setActiveId(action.actionId);
        }}
        onDragEnd={() => setActiveId(null)}
        draggable
      >
        <div className="action-header">
          <h4>{action.title}</h4>
          <button
            onMouseDown={stopDrag}
            onClick={() => handleDelete(action.actionId)}
            className="delete-button"
            title="Delete action"
          >
            ×
          </button>
        </div>

        {action.description && (
          <p className="action-description">{action.description}</p>
        )}

        <div className="action-meta">
          <span className="action-topic">📊 {action.insightTopic}</span>
          <span className={`action-due ${overdue ? 'overdue' : ''}`}>
            📅 {formatDate(action.dueDate)}
            {overdue && ' (Overdue)'}
          </span>
          {action.assignedTo && (
            <span className="action-assigned">👤 {action.assignedTo}</span>
          )}
        </div>

        <div className="action-actions">
          {action.status === 'pending' && (
            <button
              onMouseDown={stopDrag}
              onClick={async () => {
                try {
                  await updateAction(action.actionId, { status: 'in-progress' });
                  await loadActions();
                } catch (err: any) {
                  setError(err.message || 'Failed to update action');
                }
              }}
              className="btn-start"
            >
              Start
            </button>
          )}

          {action.status === 'in-progress' && (
            <>
              <button
                onMouseDown={stopDrag}
                onClick={async () => {
                  try {
                    await updateAction(action.actionId, { status: 'completed' });
                    await loadActions();
                  } catch (err: any) {
                    setError(err.message || 'Failed to update action');
                  }
                }}
                className="btn-complete"
              >
                Complete
              </button>
              <button
                onMouseDown={stopDrag}
                onClick={async () => {
                  try {
                    await updateAction(action.actionId, { status: 'pending' });
                    await loadActions();
                  } catch (err: any) {
                    setError(err.message || 'Failed to update action');
                  }
                }}
                className="btn-secondary"
              >
                Back to Pending
              </button>
            </>
          )}

          {action.status === 'completed' && (
            <button
              onMouseDown={stopDrag}
              onClick={async () => {
                try {
                  await updateAction(action.actionId, { status: 'in-progress' });
                  await loadActions();
                } catch (err: any) {
                  setError(err.message || 'Failed to update action');
                }
              }}
              className="btn-secondary"
            >
              Reopen
            </button>
          )}
        </div>

        <div className="action-footer">
          <button
            onMouseDown={stopDrag}
            onClick={() => handleShowNotes(action)}
            className="btn-notes"
          >
            💬 Notes {action.notes && action.notes.length > 0 && `(${action.notes.length})`}
          </button>
          <button
            onMouseDown={stopDrag}
            onClick={() => handleShowEdit(action)}
            className="btn-edit"
            title="Edit action"
          >
            ✏️ Edit
          </button>
        </div>
      </div>
    );
  };

  const DroppableColumn = ({ status, title, count, children }: { status: string; title: string; count: number; children: React.ReactNode }) => {
    const [isDragOver, setIsDragOver] = useState(false);

    return (
      <div className="actions-column">
        <h3>{title} ({count})</h3>
        <div
          className={`actions-list ${isDragOver ? 'drag-over' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={async (e) => {
            e.preventDefault();
            setIsDragOver(false);
            const actionId = e.dataTransfer.getData('text/plain');
            const action = actions.find(a => a.actionId === actionId);
            
            if (action && action.status !== status) {
              try {
                await updateAction(actionId, { status: status as any });
                await loadActions();
              } catch (err: any) {
                setError(err.message || 'Failed to update action');
              }
            }
          }}
        >
          {children}
        </div>
      </div>
    );
  };

  return (
    <div className="actions-container">
      <div className="actions-header">
        <h1>Operations <InfoPanel title="Operations" description={"Operations is your task management board for turning insights into action. Tasks are organized in a kanban-style board with three columns: Pending, In Progress, and Completed.\nTasks can be created in two ways: from the AI chatbot assistant (which can suggest tasks based on sentiment analysis and insights), or manually through the Insights page when reviewing AI-generated recommendations.\nEach task includes a title, description, the person it's assigned to, a due date, and the insight topic it relates to. Overdue tasks are highlighted in red.\nYou can drag and drop tasks between columns to update their status, or use the Start, Complete, and Reopen buttons on each card. Tasks can also be edited, deleted, or annotated with notes for collaboration.\nThe status filter at the top lets you view all tasks or filter by a specific status. Use the chatbot to ask about overdue tasks or search for specific tasks by keyword.\nTo set up the people who can be assigned to tasks, go to Administration > Properties & People and add your properties (brands) and team members."} /></h1>
        <p>Manage action items from insights and recommendations</p>
      </div>

      <div className="actions-filters">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="status-filter"
        >
          <option value="all">All Actions</option>
          <option value="pending">Pending</option>
          <option value="in-progress">In Progress</option>
          <option value="completed">Completed</option>
        </select>
        <button onClick={loadActions} className="refresh-button">
          ↻ Refresh
        </button>
      </div>

      {error && (
        <div className="error-message">
          {error}
        </div>
      )}

      {loading ? (
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading actions...</p>
        </div>
      ) : (
        <div className="actions-board">
          <DroppableColumn status="pending" title="Pending" count={pendingActions.length}>
            {pendingActions.map(action => (
              <ActionCard key={action.actionId} action={action} />
            ))}
            {pendingActions.length === 0 && (
              <p className="empty-state">No pending actions</p>
            )}
          </DroppableColumn>

          <DroppableColumn status="in-progress" title="In Progress" count={inProgressActions.length}>
            {inProgressActions.map(action => (
              <ActionCard key={action.actionId} action={action} />
            ))}
            {inProgressActions.length === 0 && (
              <p className="empty-state">No actions in progress</p>
            )}
          </DroppableColumn>

          <DroppableColumn status="completed" title="Completed" count={completedActions.length}>
            {completedActions.map(action => (
              <ActionCard key={action.actionId} action={action} />
            ))}
            {completedActions.length === 0 && (
              <p className="empty-state">No completed actions</p>
            )}
          </DroppableColumn>
        </div>
      )}

      {/* Notes Modal */}
      {showNotesModal && selectedAction && (
        <div className="modal-overlay" onClick={() => setShowNotesModal(false)}>
          <div className="modal-content notes-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Notes - {selectedAction.title}</h3>
              <button className="modal-close" onClick={() => setShowNotesModal(false)}>×</button>
            </div>
            
            <div className="modal-body">
              <div className="notes-list">
                {selectedAction.notes && selectedAction.notes.length > 0 ? (
                  selectedAction.notes.map((note: any) => (
                    <div key={note.id} className="note-item">
                      <div className="note-header">
                        <span className="note-author">{note.createdBy || 'Unknown'}</span>
                        <span className="note-date">
                          {note.createdAt ? formatDateTime(typeof note.createdAt === 'string' ? parseInt(note.createdAt) : note.createdAt) : 'Unknown date'}
                        </span>
                      </div>
                      <p className="note-text">{note.text}</p>
                    </div>
                  ))
                ) : (
                  <p className="empty-notes">No notes yet. Add your first note below.</p>
                )}
              </div>

              <div className="add-note-section">
                <textarea
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  placeholder="Add a note..."
                  rows={3}
                  className="note-input"
                />
                <button
                  onClick={handleAddNote}
                  disabled={!newNote.trim() || addingNote}
                  className="btn-add-note"
                >
                  {addingNote ? 'Adding...' : 'Add Note'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
      {/* Edit Modal */}
      {showEditModal && editingAction && (
        <div className="modal-overlay" onClick={() => setShowEditModal(false)}>
          <div className="modal-content edit-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Edit Action</h3>
              <button className="modal-close" onClick={() => setShowEditModal(false)}>×</button>
            </div>
            <div className="modal-body">
              <div className="edit-form">
                <div className="form-group">
                  <label>Title *</label>
                  <input
                    type="text"
                    value={editForm.title}
                    onChange={(e) => setEditForm({ ...editForm, title: e.target.value })}
                    placeholder="Action title"
                  />
                </div>
                <div className="form-group">
                  <label>Description</label>
                  <textarea
                    value={editForm.description}
                    onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                    placeholder="Description"
                    rows={3}
                  />
                </div>
                <div className="form-group">
                  <label>Assigned To</label>
                  <input
                    type="text"
                    value={editForm.assignedTo}
                    onChange={(e) => setEditForm({ ...editForm, assignedTo: e.target.value })}
                    placeholder="Assignee name"
                  />
                </div>
                <div className="form-group">
                  <label>Due Date</label>
                  <input
                    type="date"
                    value={editForm.dueDate}
                    onChange={(e) => setEditForm({ ...editForm, dueDate: e.target.value })}
                  />
                </div>
                <div className="form-actions">
                  <button className="btn-secondary" onClick={() => setShowEditModal(false)}>Cancel</button>
                  <button
                    className="btn-save"
                    onClick={handleSaveEdit}
                    disabled={!editForm.title.trim() || saving}
                  >
                    {saving ? 'Saving...' : 'Save Changes'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
