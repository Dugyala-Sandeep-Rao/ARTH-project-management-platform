import api from "./api";

const unwrap = (response) => response.data;

export const authApi = {
  register: (payload) => api.post("/auth/register", payload).then(unwrap),
  login: (payload) => api.post("/auth/login", payload).then(unwrap),
  logout: (refreshToken) => api.post("/auth/logout", { refresh_token: refreshToken }),
  me: () => api.get("/auth/me").then(unwrap),
};

export const projectsApi = {
  list: (params) => api.get("/projects", { params }).then(unwrap),
  get: (id) => api.get(`/projects/${id}`).then(unwrap),
  create: (payload) => api.post("/projects", payload).then(unwrap),
  update: (id, payload) => api.patch(`/projects/${id}`, payload).then(unwrap),
  remove: (id) => api.delete(`/projects/${id}`),
  members: (id) => api.get(`/projects/${id}/members`).then(unwrap),
  addMember: (id, email) => api.post(`/projects/${id}/members`, { email }).then(unwrap),
  removeMember: (id, userId) => api.delete(`/projects/${id}/members/${userId}`),
  activity: (id, params) => api.get(`/projects/${id}/activity`, { params }).then(unwrap),
};

export const tasksApi = {
  list: (projectId, params) => api.get(`/projects/${projectId}/tasks`, { params }).then(unwrap),
  create: (projectId, payload) => api.post(`/projects/${projectId}/tasks`, payload).then(unwrap),
  get: (id) => api.get(`/tasks/${id}`).then(unwrap),
  update: (id, payload) => api.patch(`/tasks/${id}`, payload).then(unwrap),
  remove: (id) => api.delete(`/tasks/${id}`),
};

export const dashboardApi = {
  get: () => api.get("/dashboard").then(unwrap),
};
