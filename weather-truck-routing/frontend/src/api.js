import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
});

export async function planRoute({ origin, destination, departureTime, loadWeightLb }) {
  const { data } = await client.post("/plan-route/", {
    origin,
    destination,
    departure_time: departureTime,
    load_weight_lb: loadWeightLb,
  });
  return data;
}

export async function getPlan(planId) {
  const { data } = await client.get(`/plan-route/${planId}/`);
  return data;
}

export function extractErrorMessage(error) {
  if (error.response && error.response.data && error.response.data.error) {
    return error.response.data.error;
  }
  if (error.message) return error.message;
  return "Something went wrong talking to the server.";
}
