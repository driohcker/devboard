async function request(path, options = {}) {
  const config = { ...options, headers: { Accept: 'application/json', ...(options.headers || {}) } }
  if (options.body !== undefined) {
    config.headers['Content-Type'] = 'application/json'
    config.body = JSON.stringify(options.body)
  }
  let response
  try {
    response = await fetch(path, config)
  } catch (error) {
    throw new Error('无法连接本地服务，请确认 DevBoard 仍在运行')
  }
  let payload = null
  try {
    payload = await response.json()
  } catch (error) {
    // The server may return a non-JSON error page for an unexpected failure.
  }
  if (!response.ok) {
    throw new Error(payload?.error || `请求失败（${response.status}）`)
  }
  return payload
}

export const api = {
  health: () => request('/api/health'),
  listSystems: () => request('/api/systems'),
  createSystem: (body) => request('/api/systems', { method: 'POST', body }),
  updateSystem: (id, body) => request(`/api/systems/${id}`, { method: 'PATCH', body }),
  deleteSystem: (id) => request(`/api/systems/${id}`, { method: 'DELETE' }),
  refreshProjectMeta: (id, force = false) =>
    request(`/api/systems/${id}/refresh-project`, { method: 'POST', body: { force } }),
  listRequirements: (systemId) => request(`/api/systems/${systemId}/requirements`),
  listHistory: (systemId) => request(`/api/systems/${systemId}/history`),
  getRequirement: (id) => request(`/api/requirements/${id}`),
  createRequirement: (body) => request('/api/requirements', { method: 'POST', body }),
  updateRequirement: (id, body) => request(`/api/requirements/${id}`, { method: 'PATCH', body }),
  deleteRequirement: (id) => request(`/api/requirements/${id}`, { method: 'DELETE' }),
  mergeRequirements: (body) => request('/api/requirements/merge', { method: 'POST', body }),
  unmergeRequirement: (id) => request(`/api/requirements/${id}/unmerge`, { method: 'POST' }),
  completeRequirement: (id, body) => request(`/api/requirements/${id}/complete`, { method: 'POST', body }),
  reopenRequirement: (id) => request(`/api/requirements/${id}/reopen`, { method: 'POST' }),
  addMilestone: (id, body) => request(`/api/requirements/${id}/milestones`, { method: 'POST', body }),
  updateMilestone: (id, body) => request(`/api/milestones/${id}`, { method: 'PATCH', body }),
  deleteMilestone: (id) => request(`/api/milestones/${id}`, { method: 'DELETE' }),
  uploadImage: (body) => request('/api/images', { method: 'POST', body }),
  exportData: () => request('/api/export'),
  createDemo: () => request('/api/demo', { method: 'POST' }),
  shutdown: () => request('/api/shutdown', { method: 'POST' }),
}
