import api from './api'

// Get dealer profile
export const getDealerProfile = async () => {
  try {
    const response = await api.get('/dealer/profile')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Update dealer profile
export const updateDealerProfile = async (profileData) => {
  try {
    const response = await api.put('/dealer/profile', profileData)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get available pickup requests
export const getDealerRequests = async () => {
  try {
    const response = await api.get('/dealer/requests')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Accept a pickup request
export const acceptRequest = async (requestId) => {
  try {
    const response = await api.patch(
      `/dealer/requests/${requestId}/accept`
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Reject a pickup request
export const rejectRequest = async (requestId) => {
  try {
    const response = await api.patch(
      `/dealer/requests/${requestId}/reject`
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Submit a counter offer
export const submitCounterOffer = async (requestId, offerData) => {
  try {
    const response = await api.post(
      `/dealer/requests/${requestId}/counter-offer`,
      offerData
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Confirm actual pickup weight
export const confirmPickupWeight = async (requestId, weightData) => {
  try {
    const response = await api.post(
      `/dealer/requests/${requestId}/weight`,
      weightData
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}