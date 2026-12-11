// js/api.js
// Here the frontend talks to the backend (server.py).
// Every function sends a request to /api/... and gets JSON back.

const API_URL = "/api";

async function apiRequest(path, method = "GET", data = null) {
  const options = { method: method, headers: {} };
  if (data !== null) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const token = localStorage.getItem("token");
  if (token) {
    options.headers["Authorization"] = "Bearer " + token;
  }

  let response;
  let result;
  try {
    response = await fetch(API_URL + path, options);
    result = await response.json();
  } catch (error) {
    throw new Error("Backend is offline. Start it in Terminal: python3 server.py");
  }
  if (!response.ok) {
    throw new Error(result.error || "Server error");
  }
  return result;
}

// ----- Products -----

function getProducts() {
  return apiRequest("/products");
}

// ----- Accounts -----

function register(username, password) {
  return apiRequest("/register", "POST", { username: username, password: password });
}

async function login(username, password) {
  const result = await apiRequest("/login", "POST", { username: username, password: password });
  localStorage.setItem("token", result.token);
  localStorage.setItem("username", result.username);
  return result;
}

async function logout() {
  try {
    await apiRequest("/logout", "POST", {});
  } finally {
    localStorage.removeItem("token");
    localStorage.removeItem("username");
  }
}

function getMe() {
  return apiRequest("/me");
}

function isLoggedIn() {
  return localStorage.getItem("token") !== null;
}

// ----- Orders -----

function buy(productId, quantity = 1) {
  return apiRequest("/orders", "POST", { product_id: productId, quantity: quantity });
}

function getMyOrders() {
  return apiRequest("/orders");
}
