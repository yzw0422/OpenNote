-- Generated from backend/app/models using SQLAlchemy MySQL dialect.
-- Change the database name below if MYSQL_DATABASE in .env is different.
CREATE DATABASE IF NOT EXISTS `chat_history` CHARACTER SET utf8mb4;
USE `chat_history`;

CREATE TABLE `agent_checkpoint_writes` (
    `thread_id` VARCHAR(255) NOT NULL,
    `checkpoint_ns` VARCHAR(255) NOT NULL,
    `checkpoint_id` VARCHAR(64) NOT NULL,
    `task_id` VARCHAR(64) NOT NULL,
    `idx` INTEGER NOT NULL,
    `channel` VARCHAR(255) NOT NULL,
    `type` VARCHAR(64),
    `value` LONGBLOB NOT NULL,
    PRIMARY KEY (`thread_id`, `checkpoint_ns`, `checkpoint_id`, `task_id`, `idx`)
);

CREATE TABLE `agent_checkpoints` (
    `thread_id` VARCHAR(255) NOT NULL,
    `checkpoint_ns` VARCHAR(255) NOT NULL,
    `checkpoint_id` VARCHAR(64) NOT NULL,
    `parent_checkpoint_id` VARCHAR(64),
    `type` VARCHAR(64),
    `checkpoint` LONGBLOB NOT NULL,
    `metadata` LONGBLOB NOT NULL,
    PRIMARY KEY (`thread_id`, `checkpoint_ns`, `checkpoint_id`)
);

CREATE TABLE `chat_sessions` (
    `id` VARCHAR(64) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `pending_run_id` VARCHAR(64) NULL,
    `metadata` JSON NOT NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`)
);

CREATE TABLE `graph_build_tasks` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `source_id` VARCHAR(36) NOT NULL,
    `source_type` VARCHAR(10) NOT NULL COMMENT 'note/doc(null=manual, not auto-cleaned)',
    `title` VARCHAR(255) NOT NULL COMMENT 'note title or document name',
    `content_hash` VARCHAR(64) NOT NULL,
    `payload` LONGTEXT NOT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'pending',
    `attempts` INTEGER NOT NULL,
    `force` BOOL NOT NULL,
    `run_token` VARCHAR(36),
    `error_message` TEXT,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uq_graph_build_user_source` UNIQUE (`user_id`, `source_type`, `source_id`)
);

CREATE TABLE `graph_docs` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `filename` VARCHAR(255) NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`, `user_id`)
);

CREATE TABLE `graph_entities` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `name` VARCHAR(50) NOT NULL,
    `display_name` VARCHAR(50) NOT NULL,
    `type_id` VARCHAR(36) NOT NULL,
    `description` TEXT,
    `aliases` JSON NOT NULL,
    `confidence` FLOAT NOT NULL,
    `source_note_ids` JSON NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    `updated_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`),
    CONSTRAINT `uq_graph_entity_user_name` UNIQUE (`user_id`, `name`)
);

CREATE TABLE `graph_entity_edges` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `entity_id` VARCHAR(36) NOT NULL,
    `note_id` VARCHAR(36) NOT NULL,
    `source_type` VARCHAR(10) NOT NULL DEFAULT 'note',
    `mention_count` INTEGER NOT NULL,
    `context` JSON NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`)
);

CREATE TABLE `graph_entity_types` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `name` VARCHAR(50) NOT NULL,
    `display_name` VARCHAR(50) NOT NULL,
    `color` VARCHAR(50) NOT NULL,
    `icon` VARCHAR(50),
    `is_system` BOOL NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    `updated_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`)
);

CREATE TABLE `graph_extract_logs` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `note_id` VARCHAR(36) NOT NULL,
    `source_type` VARCHAR(10) NOT NULL DEFAULT 'note',
    `content_hash` VARCHAR(64) NOT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'pending',
    `new_count` INTEGER NOT NULL,
    `update_count` INTEGER NOT NULL,
    `error_message` TEXT,
    `triggered_at` DATETIME DEFAULT now(),
    `finished_at` DATETIME,
    PRIMARY KEY (`id`),
    CONSTRAINT `uq_graph_extract_user_note_type` UNIQUE (`user_id`, `note_id`, `source_type`)
);

CREATE TABLE `graph_note_edges` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `source_id` VARCHAR(36) NOT NULL,
    `target_note_id` VARCHAR(36) NOT NULL,
    `kind` VARCHAR(20) NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`)
);

CREATE TABLE `graph_relations` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `source_id` VARCHAR(36) NOT NULL,
    `target_id` VARCHAR(36) NOT NULL,
    `relation_type` VARCHAR(50) NOT NULL,
    `properties` JSON NOT NULL,
    `confidence` FLOAT NOT NULL,
    `source_note_ids` VARCHAR(36) NOT NULL,
    `source_type` VARCHAR(10) NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT now(),
    `updated_at` DATETIME NOT NULL DEFAULT now(),
    PRIMARY KEY (`id`)
);

CREATE TABLE `note_templates` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `icon` VARCHAR(50),
    `category` VARCHAR(50),
    `title` VARCHAR(200),
    `content` TEXT,
    `tags` JSON,
    `is_default` BOOL NOT NULL,
    `sort_order` INTEGER,
    `created_at` DATETIME DEFAULT now(),
    `updated_at` DATETIME DEFAULT now(),
    PRIMARY KEY (`id`)
);

CREATE TABLE `notes` (
    `id` VARCHAR(36) NOT NULL COMMENT 'UUID',
    `user_id` VARCHAR(36) NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `content` TEXT NOT NULL,
    `tags` JSON NOT NULL,
    `category` VARCHAR(32) NOT NULL,
    `is_pinned` BOOL NOT NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`)
);

CREATE TABLE `users_service` (
    `uuid` VARCHAR(36) NOT NULL,
    `username` VARCHAR(255) NOT NULL,
    `email` VARCHAR(255) NOT NULL,
    `telephone` VARCHAR(255) NOT NULL,
    `password` VARCHAR(255) NOT NULL,
    `is_active` BOOL NOT NULL,
    `status` INTEGER NOT NULL,
    `gender` INTEGER,
    `bio` TEXT,
    `avatar` VARCHAR(255),
    `data_joined` DATETIME NOT NULL,
    `last_login` DATETIME,
    PRIMARY KEY (`uuid`),
    UNIQUE (`email`),
    UNIQUE (`telephone`)
);

CREATE TABLE `chat_messages` (
    `id` INTEGER NOT NULL AUTO_INCREMENT,
    `session_id` VARCHAR(64) NOT NULL,
    `role` VARCHAR(32) NOT NULL,
    `content` TEXT NOT NULL,
    `metadata` JSON NOT NULL,
    `created_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    FOREIGN KEY (`session_id`) REFERENCES `chat_sessions` (`id`)
);

CREATE TABLE `review_records` (
    `id` VARCHAR(36) NOT NULL COMMENT 'UUID',
    `note_id` VARCHAR(36) NOT NULL,
    `user_id` VARCHAR(36) NOT NULL,
    `last_reviewed_at` DATETIME,
    `review_count` INTEGER,
    `next_review_at` DATETIME,
    `interval_days` INTEGER,
    `created_at` DATETIME DEFAULT now(),
    PRIMARY KEY (`id`),
    FOREIGN KEY (`note_id`) REFERENCES `notes` (`id`) ON DELETE CASCADE
);

CREATE INDEX `ix_agent_checkpoints_thread_id` ON `agent_checkpoints` (`thread_id`);
CREATE INDEX `ix_chat_messages_id` ON `chat_messages` (`id`);
CREATE INDEX `ix_chat_sessions_id` ON `chat_sessions` (`id`);
CREATE INDEX `ix_chat_sessions_user_id` ON `chat_sessions` (`user_id`);
CREATE INDEX `ix_chat_sessions_pending_run_id` ON `chat_sessions` (`pending_run_id`);
CREATE INDEX `ix_graph_build_tasks_source_id` ON `graph_build_tasks` (`source_id`);
CREATE INDEX `ix_graph_build_tasks_user_id` ON `graph_build_tasks` (`user_id`);
CREATE INDEX `ix_graph_docs_user_id` ON `graph_docs` (`user_id`);
CREATE INDEX `ix_graph_entity_edges_entity_id` ON `graph_entity_edges` (`entity_id`);
CREATE INDEX `ix_graph_entity_edges_note_id` ON `graph_entity_edges` (`note_id`);
CREATE INDEX `ix_graph_entity_edges_user_id` ON `graph_entity_edges` (`user_id`);
CREATE INDEX `ix_graph_extract_logs_note_id` ON `graph_extract_logs` (`note_id`);
CREATE INDEX `ix_graph_extract_logs_user_id` ON `graph_extract_logs` (`user_id`);
CREATE INDEX `ix_graph_note_edges_kind` ON `graph_note_edges` (`kind`);
CREATE INDEX `ix_graph_note_edges_source_id` ON `graph_note_edges` (`source_id`);
CREATE INDEX `ix_graph_note_edges_target_note_id` ON `graph_note_edges` (`target_note_id`);
CREATE INDEX `ix_graph_note_edges_user_id` ON `graph_note_edges` (`user_id`);
CREATE INDEX `ix_graph_relations_source_id` ON `graph_relations` (`source_id`);
CREATE INDEX `ix_graph_relations_target_id` ON `graph_relations` (`target_id`);
CREATE INDEX `ix_graph_relations_user_id` ON `graph_relations` (`user_id`);
CREATE INDEX `ix_note_templates_user_id` ON `note_templates` (`user_id`);
CREATE INDEX `ix_notes_user_id` ON `notes` (`user_id`);
CREATE INDEX `ix_review_records_user_id` ON `review_records` (`user_id`);
