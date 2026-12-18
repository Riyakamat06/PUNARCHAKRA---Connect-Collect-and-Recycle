import api from './api'

// Get all scrap listings of the seller
export const getSellerListings = async () => {
  try {
    const response = await api.get('/seller/listings')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Create a new scrap listing
export const createSellerListing = async (listingData) => {
  try {
    const response = await api.post('/seller/listings', listingData)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Update an existing scrap listing
export const updateSellerListing = async (listingId, listingData) => {
  try {
    const response = await api.put(
      `/seller/listings/${listingId}`,
      listingData
    )
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Delete a scrap listing
export const deleteSellerListing = async (listingId) => {
  try {
    const response = await api.delete(`/seller/listings/${listingId}`)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get dealer search results for a listing
export const searchDealers = async (listingId, filters = {}) => {
  try {
    const response = await api.get(`/seller/listings/${listingId}/dealers`, {
      params: filters
    })
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Send a pickup request to a dealer
export const sendPickupRequest = async (requestData) => {
  try {
    const response = await api.post('/seller/requests', requestData)
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}

// Get seller's pickup requests
export const getSellerRequests = async () => {
  try {
    const response = await api.get('/seller/requests')
    return response.data
  } catch (error) {
    throw error.response?.data || error
  }
}