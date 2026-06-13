import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export async function uploadContract(file, onProgress) {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post('/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => onProgress && onProgress(Math.round((e.loaded / e.total) * 100)),
  })
  return data
}

export async function analyseContract(documentId) {
  const { data } = await api.get(`/analyse/${documentId}`)
  return data
}

export async function queryContract(documentId, question) {
  const { data } = await api.post('/query', { document_id: documentId, question })
  return data
}