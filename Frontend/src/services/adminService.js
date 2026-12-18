import api from './api'

// Get dashboard statistics
export const getAdminDashboard = async () => {
  try {
    const response = await api.get('/admin/dashboard')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get dealers waiting for verification
export const getPendingDealers = async () => {
  try {
    const response = await api.get('/admin/dealers/pending')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Verify a dealer
export const verifyDealer = async (dealerId) => {
  try {
    const response = await api.patch(
      `/admin/dealers/${dealerId}/verify`
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Reject a dealer
export const rejectDealer = async (dealerId) => {
  try {
    const response = await api.patch(
      `/admin/dealers/${dealerId}/reject`
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get all scrap categories
export const getCategories = async () => {
  try {
    const response = await api.get('/admin/categories')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Add a scrap category
export const addCategory = async (categoryData) => {
  try {
    const response = await api.post('/admin/categories', categoryData)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Delete a scrap category
export const deleteCategory = async (categoryId) => {
  try {
    const response = await api.delete(`/admin/categories/${categoryId}`)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get weight mismatch reports
export const getWeightMismatches = async () => {
  try {
    const response = await api.get('/admin/weight-mismatches')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}