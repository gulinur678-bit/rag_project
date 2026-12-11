export type Role = "admin" | "user";
export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Source {
  ref: number;
  document_id: string;
  document_title: string;
  filename: string;
  page: number;
  snippet: string;
  score: number;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[] | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface ChatResponse {
  conversation_id: string;
  message: Message;
  latency_ms: number;
}

export interface PdfDocument {
  id: string;
  title: string;
  original_filename: string;
  size_bytes: number;
  page_count: number;
  status: DocumentStatus;
  progress: number;
  error_message: string | null;
  uploaded_by: string | null;
  created_at: string;
  processed_at: string | null;
}

export interface LibraryDocument {
  id: string;
  title: string;
  original_filename: string;
  page_count: number;
  created_at: string;
}

export interface AdminStats {
  users_total: number;
  users_active: number;
  documents_total: number;
  documents_ready: number;
  documents_processing: number;
  documents_failed: number;
  chunks_total: number;
  conversations_total: number;
  messages_total: number;
  storage_bytes: number;
}

export interface Health {
  status: string;
  database: boolean;
  ai_configured: boolean;
  environment: string;
  version: string;
}
