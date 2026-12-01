/** REST API v1 client for Repetitor Studio */

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: options.body instanceof FormData
      ? undefined
      : { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }

  if (!response.ok) {
    const message = data?.error?.message || `Ошибка сервера (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    error.field = data?.error?.field || null;
    throw error;
  }

  return data;
}

export const api = {
  // Lessons (Telemost)
  getLessons: () => request("/api/v1/lessons"),
  createLesson: (payload) => request("/api/v1/lessons", { method: "POST", body: JSON.stringify(payload) }),
  updateLesson: (id, payload) => request(`/api/v1/lessons/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteLesson: (id) => request(`/api/v1/lessons/${id}`, { method: "DELETE" }),

  // PDF Archives
  getArchives: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.subject) qs.set("subject", params.subject);
    if (params.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/v1/archives${suffix}`);
  },
  uploadArchive: (formData) => request("/api/v1/archives", { method: "POST", body: formData }),
  updateArchive: (id, payload) =>
    request(`/api/v1/archives/${id}`, {
      method: "PATCH",
      body: payload instanceof FormData ? payload : JSON.stringify(payload),
    }),
  deleteArchive: (id) => request(`/api/v1/archives/${id}`, { method: "DELETE" }),

  // Homeworks & Submissions
  getHomeworks: (studentName = "") => {
    const qs = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
    return request(`/api/v1/homeworks${qs}`);
  },
  createHomework: (payload) => request("/api/v1/homeworks", { method: "POST", body: JSON.stringify(payload) }),
  updateHomework: (id, payload) => request(`/api/v1/homeworks/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteHomework: (id) => request(`/api/v1/homeworks/${id}`, { method: "DELETE" }),
  submitHomework: (hwId, formData) => request(`/api/v1/homeworks/${hwId}/submissions`, { method: "POST", body: formData }),
  getSubmissions: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.homeworkId) qs.set("homework_id", String(params.homeworkId));
    if (params.status) qs.set("status", params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/v1/submissions${suffix}`);
  },
  reviewSubmission: (subId, payload) =>
    request(`/api/v1/submissions/${subId}/review`, { method: "PATCH", body: JSON.stringify(payload) }),
  generateHomeworkAiDraft: (subId) =>
    request(`/api/v1/submissions/${subId}/ai-draft`, { method: "POST" }),

  // Practice Exams (ОГЭ / ЕГЭ / Проверочная)
  getExams: (role = "student", examType = "") => {
    const qs = new URLSearchParams({ role });
    if (examType) qs.set("exam_type", examType);
    return request(`/api/v1/exams?${qs.toString()}`);
  },
  getExamDetail: (id, role = "student") => request(`/api/v1/exams/${id}?role=${encodeURIComponent(role)}`),
  createExam: (payload) => request("/api/v1/exams", { method: "POST", body: JSON.stringify(payload) }),
  updateExam: (id, payload) => request(`/api/v1/exams/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteExam: (id) => request(`/api/v1/exams/${id}`, { method: "DELETE" }),
  addQuestion: (variantId, payload) =>
    request(`/api/v1/exams/${variantId}/questions`, { method: "POST", body: JSON.stringify(payload) }),
  updateQuestion: (questionId, payload) =>
    request(`/api/v1/questions/${questionId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteQuestion: (questionId) => request(`/api/v1/questions/${questionId}`, { method: "DELETE" }),
  submitAttempt: (variantId, payload) =>
    request(`/api/v1/exams/${variantId}/attempts`, { method: "POST", body: JSON.stringify(payload) }),
  getAttempts: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.variantId) qs.set("variant_id", String(params.variantId));
    if (params.studentName) qs.set("student_name", params.studentName);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/v1/attempts${suffix}`);
  },
  reviewAttempt: (attemptId, payload) =>
    request(`/api/v1/attempts/${attemptId}/review`, { method: "PATCH", body: JSON.stringify(payload) }),

  // AI Assistant
  getAssistantSettings: (studentName = "") => {
    const qs = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
    return request(`/api/v1/assistant/settings${qs}`);
  },
  updateAssistantSettings: (payload) =>
    request("/api/v1/assistant/settings", { method: "PATCH", body: JSON.stringify(payload) }),
  checkAssistantConnection: () => request("/api/v1/assistant/settings/check", { method: "POST" }),
  getAssistantMessages: (studentName) =>
    request(`/api/v1/assistant/messages?student_name=${encodeURIComponent(studentName)}`),
  sendAssistantMessage: (payload) =>
    request("/api/v1/assistant/messages", { method: "POST", body: JSON.stringify(payload) }),
  clearAssistantMessages: (studentName) =>
    request(`/api/v1/assistant/messages?student_name=${encodeURIComponent(studentName)}`, { method: "DELETE" }),

  // Student <-> Teacher Messages (with private AI draft for teacher)
  getMessages: (role = "student", studentName = "") => {
    const qs = new URLSearchParams({ role });
    if (studentName) qs.set("student_name", studentName);
    return request(`/api/v1/messages?${qs.toString()}`);
  },
  sendStudentMessage: (payload) =>
    request("/api/v1/messages", { method: "POST", body: JSON.stringify(payload) }),
  regenerateMessageDraft: (id) =>
    request(`/api/v1/messages/${id}/draft`, { method: "POST" }),
  replyStudentMessage: (id, payload) =>
    request(`/api/v1/messages/${id}/reply`, { method: "PATCH", body: JSON.stringify(payload) }),
};
