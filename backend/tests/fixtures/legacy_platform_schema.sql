-- Schema of data/platform.db as created by Base.metadata.create_all before Alembic was introduced
-- (plus the four notification columns that were added by an ad-hoc ALTER). Used to test adoption of existing databases.
CREATE TABLE users (
	id INTEGER NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	email_verified_at DATETIME, 
	notification_prefs JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE rate_hits (
	"key" VARCHAR(200) NOT NULL, 
	window_start FLOAT NOT NULL, 
	count INTEGER NOT NULL, 
	PRIMARY KEY ("key")
);
CREATE TABLE otp_codes (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	purpose VARCHAR(32) NOT NULL, 
	code_hash VARCHAR(128) NOT NULL, 
	expires_at DATETIME NOT NULL, 
	attempts INTEGER NOT NULL, 
	consumed_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE auth_sessions (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	created_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	last_seen_at DATETIME NOT NULL, 
	user_agent VARCHAR(300) NOT NULL, 
	ip VARCHAR(64) NOT NULL, 
	revoked_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE chatbots (
	id VARCHAR(40) NOT NULL, 
	user_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	website_url VARCHAR(2048) NOT NULL, 
	build_status VARCHAR(20) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	archived_at DATETIME, 
	deleted_at DATETIME, 
	pages_indexed INTEGER NOT NULL, 
	chunks_indexed INTEGER NOT NULL, 
	last_crawled_at DATETIME, 
	schedule_type VARCHAR(16) NOT NULL, 
	schedule_cron VARCHAR(120) NOT NULL, 
	schedule_paused BOOLEAN NOT NULL, 
	next_crawl_at DATETIME, 
	max_pages INTEGER NOT NULL, 
	settings JSON NOT NULL, 
	widget JSON NOT NULL, 
	allowed_domains JSON NOT NULL, 
	conversion_rules JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE notifications (
	id INTEGER NOT NULL, 
	user_id INTEGER, 
	kind VARCHAR(40) NOT NULL, 
	dedupe_key VARCHAR(200) NOT NULL, 
	to_email VARCHAR(254) NOT NULL, 
	subject VARCHAR(300) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	error TEXT, 
	created_at DATETIME NOT NULL, 
	sent_at DATETIME, attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at DATETIME, text_body TEXT, html_body TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (dedupe_key)
);
CREATE TABLE crawl_executions (
	id VARCHAR(40) NOT NULL, 
	chatbot_id VARCHAR(40) NOT NULL, 
	"trigger" VARCHAR(16) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	stages JSON NOT NULL, 
	current_stage VARCHAR(40) NOT NULL, 
	created_at DATETIME NOT NULL, 
	started_at DATETIME, 
	completed_at DATETIME, 
	pages_discovered INTEGER NOT NULL, 
	pages_crawled INTEGER NOT NULL, 
	pages_new INTEGER NOT NULL, 
	pages_updated INTEGER NOT NULL, 
	pages_unchanged INTEGER NOT NULL, 
	pages_removed INTEGER NOT NULL, 
	pages_failed INTEGER NOT NULL, 
	error TEXT, 
	report JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(chatbot_id) REFERENCES chatbots (id) ON DELETE CASCADE
);
CREATE TABLE pages (
	id INTEGER NOT NULL, 
	chatbot_id VARCHAR(40) NOT NULL, 
	page_id VARCHAR(32) NOT NULL, 
	url VARCHAR(2048) NOT NULL, 
	title VARCHAR(500) NOT NULL, 
	summary TEXT NOT NULL, 
	category VARCHAR(40) NOT NULL, 
	content_hash VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	render_method VARCHAR(16) NOT NULL, 
	words INTEGER NOT NULL, 
	chunks INTEGER NOT NULL, 
	failures INTEGER NOT NULL, 
	first_seen_at DATETIME NOT NULL, 
	last_crawled_at DATETIME, 
	last_changed_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (chatbot_id, url), 
	FOREIGN KEY(chatbot_id) REFERENCES chatbots (id) ON DELETE CASCADE
);
CREATE TABLE conversations (
	id VARCHAR(40) NOT NULL, 
	chatbot_id VARCHAR(40) NOT NULL, 
	visitor_id VARCHAR(64) NOT NULL, 
	returning_visitor BOOLEAN NOT NULL, 
	is_preview BOOLEAN NOT NULL, 
	page_url VARCHAR(2048) NOT NULL, 
	user_agent VARCHAR(300) NOT NULL, 
	started_at DATETIME NOT NULL, 
	last_message_at DATETIME NOT NULL, 
	message_count INTEGER NOT NULL, 
	unanswered_count INTEGER NOT NULL, 
	converted_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(chatbot_id) REFERENCES chatbots (id) ON DELETE CASCADE
);
CREATE TABLE messages (
	id INTEGER NOT NULL, 
	conversation_id VARCHAR(40) NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	grounded BOOLEAN NOT NULL, 
	fallback BOOLEAN NOT NULL, 
	sources JSON NOT NULL, 
	latency_ms INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);
CREATE TABLE conversion_events (
	id INTEGER NOT NULL, 
	chatbot_id VARCHAR(40) NOT NULL, 
	conversation_id VARCHAR(40) NOT NULL, 
	visitor_id VARCHAR(64) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	rule_type VARCHAR(20) NOT NULL, 
	page_url VARCHAR(2048) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (conversation_id, name), 
	FOREIGN KEY(chatbot_id) REFERENCES chatbots (id) ON DELETE CASCADE, 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_otp_codes_user_id ON otp_codes (user_id);
CREATE UNIQUE INDEX ix_auth_sessions_token_hash ON auth_sessions (token_hash);
CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);
CREATE INDEX ix_chatbots_user_id ON chatbots (user_id);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);
CREATE INDEX ix_crawl_executions_chatbot_id ON crawl_executions (chatbot_id);
CREATE INDEX ix_crawl_executions_status ON crawl_executions (status);
CREATE INDEX ix_pages_chatbot_id ON pages (chatbot_id);
CREATE INDEX ix_conversations_visitor_id ON conversations (visitor_id);
CREATE INDEX ix_conv_bot_started ON conversations (chatbot_id, started_at);
CREATE INDEX ix_conversations_chatbot_id ON conversations (chatbot_id);
CREATE INDEX ix_messages_conversation_id ON messages (conversation_id);
CREATE INDEX ix_conversion_events_chatbot_id ON conversion_events (chatbot_id);
CREATE INDEX ix_conversion_events_conversation_id ON conversion_events (conversation_id);
