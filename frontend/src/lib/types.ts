export type ChatbotStatus = "active" | "inactive" | "processing" | "failed" | "archived";

export type Progress = {
  id: string; trigger: "initial" | "manual" | "scheduled"; status: ExecutionStatus; stage: string; stage_title: string;
  stage_detail: string; done: number; total: number; created_at: string; error: string | null;
};
export type ExecutionStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export type BotSettings = {
  industry: string; personality: string; language: string; instructions: string; welcome_message: string;
  fallback_message: string; max_response_tokens: number; knowledge_only: boolean;
};
export type WidgetSettings = {
  title: string; subtitle: string; color: string; position: "right" | "left"; launcher_label: string; show_sources: boolean; open_on_load: boolean;
};
export type ConversionRule = { type: "url_visit" | "custom_event" | "source_link_click"; name: string; value: string };

export type Chatbot = {
  id: string; name: string; website_url: string; status: ChatbotStatus; build_status: "processing" | "ready" | "failed";
  enabled: boolean; archived_at: string | null; pages_indexed: number; chunks_indexed: number; conversations: number;
  last_crawled_at: string | null; next_crawl_at: string | null; schedule: { type: string; cron: string; paused: boolean; timezone: string; summary: string };
  max_pages: number; created_at: string; updated_at: string; settings: BotSettings; widget: WidgetSettings;
  allowed_domains: string[]; conversion_rules: ConversionRule[]; latest_execution: Progress | null;
};
export type ChatbotDetail = Chatbot & {
  integration: { snippet: string; endpoint: string; widget_url: string };
  page_counts: Record<string, number>;
};
export type Paged<T> = { items: T[]; total: number; page: number; page_size: number; pages: number };
export type ChatbotList = Paged<Chatbot> & { counts: Record<string, number> };

export type Stage = { id: string; title: string; status: "pending" | "running" | "done" | "error"; detail: string; started_at: string | null; completed_at: string | null };
export type Execution = {
  id: string; trigger: "initial" | "manual" | "scheduled"; status: ExecutionStatus; current_stage: string; created_at: string;
  started_at: string | null; completed_at: string | null; duration_seconds: number | null; pages_discovered: number;
  pages_crawled: number; pages_new: number; pages_updated: number; pages_unchanged: number; pages_removed: number;
  pages_failed: number; error: string | null; stages?: Stage[];
  report?: { failed_pages?: { url: string; error: string }[]; blocked_pages?: { url: string; error: string }[]; skipped_reasons?: Record<string, number>;
             dynamically_rendered_pages?: number; static_or_server_rendered_pages?: number; seconds?: number; duplicate_pages?: unknown[];
             insufficient_content_pages?: unknown[]; found_only_via_links?: string[] };
};
export type PageRow = {
  id: number; url: string; title: string; summary: string; category: string; status: "active" | "unavailable" | "removed";
  render_method: string; words: number; chunks: number; first_seen_at: string; last_crawled_at: string | null; last_changed_at: string | null;
};
export type Schedule = {
  type: string; cron: string; paused: boolean; timezone: string; days: number[] | null; time: string | null; summary: string;
  next_crawl_at: string | null; upcoming: string[]; last_crawled_at: string | null;
  recent_scheduled_runs: Execution[]; available_types: string[]; min_custom_interval_minutes: number;
};
export type ConversationRow = {
  id: string; chatbot_id: string; chatbot_name: string; visitor_id: string; visitor_type: "new" | "returning"; page_url: string;
  started_at: string; last_message_at: string; message_count: number; unanswered_count: number; converted: boolean;
  converted_at: string | null; status: "active" | "ended"; duration_seconds: number; first_message: string; is_preview: boolean;
};
export type ConversationDetail = ConversationRow & {
  user_agent: string; visitor_conversations: number;
  messages: { id: number; role: "user" | "assistant"; content: string; grounded: boolean; fallback: boolean; sources: { url: string; title: string }[]; latency_ms: number; created_at: string }[];
  conversions: { name: string; rule_type: string; page_url: string; created_at: string }[];
};
export type SeriesPoint = {
  date: string; conversations: number; messages: number; conversions: number; visitors: number; conversion_rate: number;
  cumulative_conversations: number; chatbots_total?: number;
};
export type Analytics = {
  range: { from: string; to: string; granularity: "day" | "week" | "month" };
  totals: { conversations: number; messages: number; unique_visitors: number; returning_visitors: number; new_visitors: number;
            conversions: number; conversion_rate: number; avg_duration_seconds: number; avg_messages_per_conversation: number; unanswered_messages: number };
  series: SeriesPoint[];
  top_questions: { question: string; count: number }[];
  unanswered_questions: { question: string; count: number; last_asked: string }[];
  conversion_definition?: string; conversion_rules?: ConversionRule[];
};
export type Dashboard = Analytics & {
  stats: { total_chatbots: number; active_chatbots: number; archived_chatbots: number; processing_chatbots: number; failed_chatbots: number;
           inactive_chatbots: number; total_conversations: number; total_messages: number; conversion_rate: number; avg_conversations_per_chatbot: number };
  status_breakdown: Record<ChatbotStatus, number>;
  performance: { id: string; name: string; status: ChatbotStatus; conversations: number; messages: number; conversions: number; conversion_rate: number }[];
  in_progress: Chatbot[];
};
export type DigestFrequency = "off" | "daily" | "weekly";
export type NotificationToggle = "chatbot_started" | "chatbot_completed" | "chatbot_failed" | "crawl_completed" | "crawl_failed" | "account_alerts";
export type NotificationPrefs = Partial<Record<NotificationToggle, boolean>> & { update_digest?: DigestFrequency };
export type User = {
  id: number; email: string; name: string; email_verified: boolean; created_at: string; notification_prefs: NotificationPrefs;
  /** IANA time zone used for times in emails (e.g. "Europe/London"). */
  timezone?: string;
};

/** Second step of sign-in: a code was emailed. */
export type LoginChallenge = { otp_required: true; email: string; expires_in: number; resend_after: number };
export type LoginResend = { sent: true; expires_in: number; resend_after: number };

export type EmailStatus = "sent" | "failed" | "retrying" | "skipped" | "pending";
export type EmailHistoryItem = {
  id: string | number; kind: string; label: string; subject: string; to_email: string; status: EmailStatus;
  attempts: number; created_at: string; sent_at: string | null; note: string;
};
export type EmailHistory = { items: EmailHistoryItem[]; total: number; page: number; page_size: number };

export type UnsubscribeInfo = { email_masked: string; category: string; label: string; subscribed: boolean };
