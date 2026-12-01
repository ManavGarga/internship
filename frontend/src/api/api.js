import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 10000,
});

export function extractApiError(error) {
  const data = error?.response?.data;
  if (data && typeof data === "object") {
    const details = Array.isArray(data.details)
      ? data.details.map((d) =>
          d.field ? `${d.field}: ${d.message}` : d.message
        )
      : [];
    return {
      message: data.message || "Request failed.",
      details,
    };
  }
  return {
    message: error?.message || "Network error while reaching the server.",
    details: [],
  };
}

export const rfqApi = {
  async listRfqs(status = "") {
    const params = status ? { status } : undefined;
    const response = await apiClient.get("/rfqs", { params });
    return response.data;
  },

  async createRfq(payload) {
    const response = await apiClient.post("/rfqs", payload);
    return response.data;
  },

  async getRfqDetail(id) {
    const response = await apiClient.get(`/rfqs/${id}`);
    return response.data;
  },

  async submitBid(id, payload) {
    const response = await apiClient.post(`/rfqs/${id}/bids`, payload);
    return response.data;
  },
};

export default apiClient;
