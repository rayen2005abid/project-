const API_BASE_URL = 'http://localhost:5000/api';

// Generic API call function
const apiCall = async (endpoint, method = 'GET', data = null) => {
  const options = {
    method,
    headers: {
      'Content-Type': 'application/json',
    },
  };

  if (data) {
    options.body = JSON.stringify(data);
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
  const result = await response.json();

  if (!response.ok) {
    throw new Error(result.error || 'API request failed');
  }

  return result;
};

// Auth API
export const authAPI = {
  login: (email, password) => 
    apiCall('/auth/login', 'POST', { email, password }),
  
  register: (userData) => 
    apiCall('/auth/register', 'POST', userData),
};

// Availability API
export const availabilityAPI = {
  getAll: (params = {}) => {
    const queryString = new URLSearchParams(params).toString();
    return apiCall(`/availabilities?${queryString}`);
  },
  
  create: (availabilityData) => 
    apiCall('/availabilities', 'POST', availabilityData),
  
  delete: (id) => 
    apiCall(`/availabilities/${id}`, 'DELETE'),
};

// Appointment API
export const appointmentAPI = {
  getAll: (params = {}) => {
    const queryString = new URLSearchParams(params).toString();
    return apiCall(`/appointments?${queryString}`);
  },
  
  create: (appointmentData) => 
    apiCall('/appointments', 'POST', appointmentData),
  
  cancel: (id) => 
    apiCall(`/appointments/${id}`, 'DELETE'),
};