import { useState, useEffect } from 'react';
import {
  listBrands,
  createBrand,
  updateBrand,
  deleteBrand,
  listPeople,
  createPerson,
  updatePerson,
  deletePerson,
  type Brand,
  type Person
} from '../../services/api';
import { UserManagement } from '../../components/Admin/UserManagement';
import './BrandsPeople.css';

export function BrandsPeople() {
  const [brands, setBrands] = useState<Brand[]>([]);
  const [people, setPeople] = useState<Person[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedBrand, setSelectedBrand] = useState<string | null>(null);
  
  // Brand form state
  const [showBrandModal, setShowBrandModal] = useState(false);
  const [brandForm, setBrandForm] = useState({ name: '', description: '' });
  const [editingBrand, setEditingBrand] = useState<Brand | null>(null);
  
  // Person form state
  const [showPersonModal, setShowPersonModal] = useState(false);
  const [personForm, setPersonForm] = useState({ name: '', email: '', role: '', brandId: '' });
  const [editingPerson, setEditingPerson] = useState<Person | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [brandsData, peopleData] = await Promise.all([
        listBrands(),
        listPeople()
      ]);
      setBrands(brandsData);
      setPeople(peopleData);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  // Brand handlers
  const handleCreateBrand = () => {
    setBrandForm({ name: '', description: '' });
    setEditingBrand(null);
    setShowBrandModal(true);
  };

  const handleEditBrand = (brand: Brand) => {
    setBrandForm({ name: brand.name, description: brand.description });
    setEditingBrand(brand);
    setShowBrandModal(true);
  };

  const handleSubmitBrand = async () => {
    if (!brandForm.name) {
      setError('Property name is required');
      return;
    }

    try {
      if (editingBrand) {
        await updateBrand(editingBrand.brandId, brandForm);
      } else {
        await createBrand(brandForm);
      }
      setShowBrandModal(false);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to save brand');
    }
  };

  const handleDeleteBrand = async (brandId: string) => {
    if (!confirm('Are you sure you want to delete this property? This will not delete associated people.')) return;
    
    try {
      await deleteBrand(brandId);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to delete brand');
    }
  };

  // Person handlers
  const handleCreatePerson = (brandId?: string) => {
    setPersonForm({ name: '', email: '', role: '', brandId: brandId || '' });
    setEditingPerson(null);
    setShowPersonModal(true);
  };

  const handleEditPerson = (person: Person) => {
    setPersonForm({
      name: person.name,
      email: person.email,
      role: person.role,
      brandId: person.brandId
    });
    setEditingPerson(person);
    setShowPersonModal(true);
  };

  const handleSubmitPerson = async () => {
    if (!personForm.name || !personForm.brandId) {
      setError('Name and Property are required');
      return;
    }

    try {
      if (editingPerson) {
        await updatePerson(editingPerson.personId, personForm);
      } else {
        await createPerson(personForm);
      }
      setShowPersonModal(false);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to save person');
    }
  };

  const handleDeletePerson = async (personId: string) => {
    if (!confirm('Are you sure you want to delete this person?')) return;
    
    try {
      await deletePerson(personId);
      await loadData();
    } catch (err: any) {
      setError(err.message || 'Failed to delete person');
    }
  };

  const getPeopleForBrand = (brandId: string) => {
    return people.filter(p => p.brandId === brandId);
  };

  const getBrandName = (brandId: string) => {
    return brands.find(b => b.brandId === brandId)?.name || 'Unknown Brand';
  };

  if (loading) {
    return (
      <div className="brands-people-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="brands-people-container">
      <div className="brands-people-header">
        <h1>Properties & People</h1>
        <p>Manage properties and their team members</p>
      </div>

      {error && (
        <div className="error-message">
          {error}
          <button onClick={() => setError(null)}>×</button>
        </div>
      )}

      <div className="brands-people-content">
        {/* User Management Section */}
        <UserManagement />

        {/* Brands Section */}
        <div className="brands-section">
          <div className="section-header">
            <h2>Properties ({brands.length})</h2>
            <button onClick={handleCreateBrand} className="btn-primary">
              + Add Property
            </button>
          </div>

          <div className="brands-list">
            {brands.map(brand => (
              <div key={brand.brandId} className="brand-card">
                <div className="brand-header">
                  <h3>{brand.name}</h3>
                  <div className="brand-actions">
                    <button onClick={() => handleEditBrand(brand)} className="btn-edit">
                      Edit
                    </button>
                    <button onClick={() => handleDeleteBrand(brand.brandId)} className="btn-delete">
                      Delete
                    </button>
                  </div>
                </div>
                {brand.description && (
                  <p className="brand-description">{brand.description}</p>
                )}
                <div className="brand-stats">
                  <span>{getPeopleForBrand(brand.brandId).length} people</span>
                  <button
                    onClick={() => handleCreatePerson(brand.brandId)}
                    className="btn-add-person"
                  >
                    + Add Person
                  </button>
                </div>

                {/* People for this brand */}
                <div className="people-list">
                  {getPeopleForBrand(brand.brandId).map(person => (
                    <div key={person.personId} className="person-item">
                      <div className="person-info">
                        <strong>{person.name}</strong>
                        {person.role && <span className="person-role">{person.role}</span>}
                        {person.email && <span className="person-email">{person.email}</span>}
                      </div>
                      <div className="person-actions">
                        <button onClick={() => handleEditPerson(person)} className="btn-icon">
                          ✏️
                        </button>
                        <button onClick={() => handleDeletePerson(person.personId)} className="btn-icon">
                          🗑️
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}

            {brands.length === 0 && (
              <div className="empty-state">
                <p>No properties yet. Create your first property to get started.</p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Brand Modal */}
      {showBrandModal && (
        <div className="modal-overlay" onClick={() => setShowBrandModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editingBrand ? 'Edit Property' : 'Create Property'}</h3>
              <button className="modal-close" onClick={() => setShowBrandModal(false)}>×</button>
            </div>
            
            <div className="modal-body">
              <div className="form-group">
                <label htmlFor="brand-name">Property Name *</label>
                <input
                  id="brand-name"
                  type="text"
                  value={brandForm.name}
                  onChange={(e) => setBrandForm({ ...brandForm, name: e.target.value })}
                  placeholder="Enter property name"
                />
              </div>

              <div className="form-group">
                <label htmlFor="brand-description">Description</label>
                <textarea
                  id="brand-description"
                  value={brandForm.description}
                  onChange={(e) => setBrandForm({ ...brandForm, description: e.target.value })}
                  placeholder="Enter property description"
                  rows={3}
                />
              </div>
            </div>

            <div className="modal-footer">
              <button
                className="btn-cancel"
                onClick={() => setShowBrandModal(false)}
              >
                Cancel
              </button>
              <button
                className="btn-save"
                onClick={handleSubmitBrand}
                disabled={!brandForm.name}
              >
                {editingBrand ? 'Update' : 'Create'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Person Modal */}
      {showPersonModal && (
        <div className="modal-overlay" onClick={() => setShowPersonModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editingPerson ? 'Edit Person' : 'Add Person'}</h3>
              <button className="modal-close" onClick={() => setShowPersonModal(false)}>×</button>
            </div>
            
            <div className="modal-body">
              <div className="form-group">
                <label htmlFor="person-name">Name *</label>
                <input
                  id="person-name"
                  type="text"
                  value={personForm.name}
                  onChange={(e) => setPersonForm({ ...personForm, name: e.target.value })}
                  placeholder="Enter person name"
                />
              </div>

              <div className="form-group">
                <label htmlFor="person-brand">Property *</label>
                <select
                  id="person-brand"
                  value={personForm.brandId}
                  onChange={(e) => setPersonForm({ ...personForm, brandId: e.target.value })}
                >
                  <option value="">Select a property</option>
                  {brands.map(brand => (
                    <option key={brand.brandId} value={brand.brandId}>
                      {brand.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label htmlFor="person-email">Email</label>
                <input
                  id="person-email"
                  type="email"
                  value={personForm.email}
                  onChange={(e) => setPersonForm({ ...personForm, email: e.target.value })}
                  placeholder="Enter email address"
                />
              </div>

              <div className="form-group">
                <label htmlFor="person-role">Role</label>
                <input
                  id="person-role"
                  type="text"
                  value={personForm.role}
                  onChange={(e) => setPersonForm({ ...personForm, role: e.target.value })}
                  placeholder="Enter role or title"
                />
              </div>
            </div>

            <div className="modal-footer">
              <button
                className="btn-cancel"
                onClick={() => setShowPersonModal(false)}
              >
                Cancel
              </button>
              <button
                className="btn-save"
                onClick={handleSubmitPerson}
                disabled={!personForm.name || !personForm.brandId}
              >
                {editingPerson ? 'Update' : 'Add'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
