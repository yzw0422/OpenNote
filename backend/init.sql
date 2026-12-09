-- OpenNotes MySQL 8.0 初始化脚本
-- 基准：2026-12-09 从运行中的 chat_history 数据库读取的 SHOW CREATE TABLE 结构。
-- 新 Docker 数据卷会通过 mysql 服务的 docker-entrypoint-initdb.d 自动执行；
-- 已经初始化过的数据卷不会重复执行，需要升级时请单独生成迁移脚本。

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `chat_history`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE `chat_history`;

CREATE TABLE IF NOT EXISTS `users_service` (
  `uuid` varchar(36) NOT NULL,
  `username` varchar(255) NOT NULL,
  `email` varchar(255) NOT NULL,
  `telephone` varchar(255) NOT NULL,
  `password` varchar(255) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `status` int NOT NULL,
  `gender` int DEFAULT NULL,
  `bio` text,
  `avatar` varchar(255) DEFAULT NULL,
  `data_joined` datetime NOT NULL,
  `last_login` datetime DEFAULT NULL,
  PRIMARY KEY (`uuid`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `telephone` (`telephone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `notes` (
  `id` varchar(36) NOT NULL COMMENT 'UUID',
  `user_id` varchar(36) NOT NULL,
  `title` varchar(255) NOT NULL,
  `content` text NOT NULL,
  `tags` json NOT NULL,
  `category` varchar(32) NOT NULL,
  `is_pinned` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_notes_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `note_templates` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `name` varchar(100) NOT NULL,
  `icon` varchar(50) DEFAULT NULL,
  `category` varchar(50) DEFAULT NULL,
  `title` varchar(200) DEFAULT NULL,
  `content` text,
  `tags` json DEFAULT NULL,
  `is_default` tinyint(1) NOT NULL,
  `sort_order` int DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_note_templates_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `review_records` (
  `id` varchar(36) NOT NULL COMMENT 'UUID',
  `note_id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `last_reviewed_at` datetime DEFAULT NULL,
  `review_count` int DEFAULT NULL,
  `next_review_at` datetime DEFAULT NULL,
  `interval_days` int DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `note_id` (`note_id`),
  KEY `ix_review_records_user_id` (`user_id`),
  CONSTRAINT `review_records_ibfk_1`
    FOREIGN KEY (`note_id`) REFERENCES `notes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `chat_sessions` (
  `id` varchar(255) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `title` varchar(255) NOT NULL,
  `metadata` json NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  `pending_run_id` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_chat_sessions_id` (`id`),
  KEY `ix_chat_sessions_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `chat_messages` (
  `id` int NOT NULL AUTO_INCREMENT,
  `session_id` varchar(64) NOT NULL,
  `role` varchar(32) NOT NULL,
  `content` text NOT NULL,
  `metadata` json NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_chat_messages_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `agent_checkpoint_writes` (
  `thread_id` varchar(255) NOT NULL,
  `checkpoint_ns` varchar(255) NOT NULL,
  `checkpoint_id` varchar(64) NOT NULL,
  `task_id` varchar(64) NOT NULL,
  `idx` int NOT NULL,
  `channel` varchar(255) NOT NULL,
  `type` varchar(64) DEFAULT NULL,
  `value` longblob NOT NULL,
  PRIMARY KEY (`thread_id`,`checkpoint_ns`,`checkpoint_id`,`task_id`,`idx`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `agent_checkpoints` (
  `thread_id` varchar(255) NOT NULL,
  `checkpoint_ns` varchar(255) NOT NULL,
  `checkpoint_id` varchar(64) NOT NULL,
  `parent_checkpoint_id` varchar(64) DEFAULT NULL,
  `type` varchar(64) DEFAULT NULL,
  `checkpoint` longblob NOT NULL,
  `metadata` longblob NOT NULL,
  PRIMARY KEY (`thread_id`,`checkpoint_ns`,`checkpoint_id`),
  KEY `ix_agent_checkpoints_thread_id` (`thread_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_build_tasks` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `source_id` varchar(36) NOT NULL,
  `source_type` varchar(10) NOT NULL COMMENT 'note/doc(null=manual, not auto-cleaned)',
  `title` varchar(255) NOT NULL COMMENT 'note title or document name',
  `content_hash` varchar(64) NOT NULL,
  `payload` longtext NOT NULL,
  `status` varchar(20) NOT NULL DEFAULT 'pending',
  `attempts` int NOT NULL,
  `force` tinyint(1) NOT NULL,
  `run_token` varchar(36) DEFAULT NULL,
  `error_message` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_graph_build_user_source` (`user_id`,`source_type`,`source_id`),
  KEY `ix_graph_build_tasks_source_id` (`source_id`),
  KEY `ix_graph_build_tasks_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_docs` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `filename` varchar(255) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`,`user_id`),
  KEY `ix_graph_docs_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_entity_types` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `name` varchar(50) NOT NULL,
  `display_name` varchar(50) NOT NULL,
  `color` varchar(50) NOT NULL,
  `icon` varchar(50) DEFAULT NULL,
  `is_system` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_entities` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `name` varchar(50) NOT NULL,
  `display_name` varchar(50) NOT NULL,
  `type_id` varchar(36) NOT NULL,
  `description` text,
  `aliases` json NOT NULL,
  `confidence` float NOT NULL,
  `source_note_ids` json NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_graph_entity_user_name` (`user_id`,`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_entity_edges` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `entity_id` varchar(36) NOT NULL,
  `note_id` varchar(36) NOT NULL,
  `source_type` varchar(10) NOT NULL DEFAULT 'note',
  `mention_count` int NOT NULL,
  `context` json NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_graph_entity_edges_entity_id` (`entity_id`),
  KEY `ix_graph_entity_edges_note_id` (`note_id`),
  KEY `ix_graph_entity_edges_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_extract_logs` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `note_id` varchar(36) NOT NULL,
  `source_type` varchar(10) NOT NULL DEFAULT 'note',
  `content_hash` varchar(64) NOT NULL,
  `status` varchar(20) NOT NULL DEFAULT 'pending',
  `new_count` int NOT NULL,
  `update_count` int NOT NULL,
  `error_message` text,
  `triggered_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `finished_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_graph_extract_user_note_type` (`user_id`,`note_id`,`source_type`),
  KEY `ix_graph_extract_logs_note_id` (`note_id`),
  KEY `ix_graph_extract_logs_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_note_edges` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `source_id` varchar(36) NOT NULL,
  `target_note_id` varchar(36) NOT NULL,
  `kind` varchar(20) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_graph_note_edges_kind` (`kind`),
  KEY `ix_graph_note_edges_source_id` (`source_id`),
  KEY `ix_graph_note_edges_target_note_id` (`target_note_id`),
  KEY `ix_graph_note_edges_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `graph_relations` (
  `id` varchar(36) NOT NULL,
  `user_id` varchar(36) NOT NULL,
  `source_id` varchar(36) NOT NULL,
  `target_id` varchar(36) NOT NULL,
  `relation_type` varchar(50) NOT NULL,
  `properties` json NOT NULL,
  `confidence` float NOT NULL,
  `source_note_ids` varchar(36) NOT NULL,
  `source_type` varchar(10) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_graph_relations_source_id` (`source_id`),
  KEY `ix_graph_relations_target_id` (`target_id`),
  KEY `ix_graph_relations_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
