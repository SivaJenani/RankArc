import client from './client';

export interface AspirantProfile {
  exam: string;
  syllabus_filename: string | null;
}

export async function getProfile(): Promise<AspirantProfile> {
  return (await client.get('/api/profile/')).data;
}

export async function saveProfile(exam: string, customExam: string, syllabus: File | null, text?: string): Promise<AspirantProfile> {
  const data = new FormData();
  data.append('exam_type', exam);
  data.append('custom_exam', customExam);
  if (syllabus) data.append('syllabus', syllabus);
  if (text !== undefined) data.append('syllabus_text', text);
  return (await client.put('/api/profile/', data)).data;
}
