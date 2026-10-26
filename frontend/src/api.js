import axios from 'axios';

const api = axios.create({
    baseURL: '/api'
});

// Attach JWT token to every request if available
api.interceptors.request.use((config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// On 401, clear token and redirect to login
api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (Array.isArray(error.response?.data?.detail)) {
            error.response.data.detail = error.response.data.detail.map((item) => item.msg).join('; ');
        }
        if (error.response?.status === 401 && error.config?.headers?.Authorization) {
            localStorage.removeItem('auth_token');
            // Only redirect if on admin page
            if (window.location.pathname.startsWith('/admin') && !window.location.pathname.includes('/login')) {
                window.location.href = '/admin/login';
            }
        }
        return Promise.reject(error);
    }
);

export default api;
