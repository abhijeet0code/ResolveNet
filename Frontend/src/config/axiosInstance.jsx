import axios from "axios";
import { resolveApiBaseUrl } from "./resolveApiBaseUrl.js";

const axiosInstance = axios.create({
  baseURL: resolveApiBaseUrl(
    import.meta.env.DEV,
    import.meta.env.VITE_API_BASE_URL
  ),
  timeout: 12000,
  withCredentials: false,
  headers: {
    Accept: "application/json",
  },
});

// Attach the short-lived access token only when one exists.
axiosInstance.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("token");
    const tokenType = localStorage.getItem("tokenType") || "Bearer";
    if (token) {
      config.headers.Authorization = `${tokenType} ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Clear stale credentials on authentication failure; do not redirect from here,
// because public pages and background requests must remain usable.
axiosInstance.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("tokenType");
    }
    return Promise.reject(error);
  }
);

export default axiosInstance;
