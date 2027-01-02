IF DB_ID(N'MeetingDB') IS NULL
    CREATE DATABASE [MeetingDB] COLLATE Latin1_General_100_CI_AI;
GO

USE [MeetingDB];
GO

IF OBJECT_ID(N'dbo.org_units', N'U') IS NULL
CREATE TABLE dbo.org_units (
    id INT IDENTITY(1,1) NOT NULL,
    name NVARCHAR(150) NOT NULL,
    kind VARCHAR(10) NOT NULL CONSTRAINT df_org_units_kind DEFAULT ('dept'),
    parent_id INT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_org_units_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_org_units PRIMARY KEY (id),
    CONSTRAINT fk_org_units_parent FOREIGN KEY (parent_id) REFERENCES dbo.org_units (id)
);
GO

IF OBJECT_ID(N'dbo.users', N'U') IS NULL
CREATE TABLE dbo.users (
    id INT IDENTITY(1,1) NOT NULL,
    username VARCHAR(50) NOT NULL,
    display_name NVARCHAR(100) NOT NULL,
    password_hash VARCHAR(100) NOT NULL,
    is_active BIT NOT NULL CONSTRAINT df_users_is_active DEFAULT (1),
    is_admin BIT NOT NULL CONSTRAINT df_users_is_admin DEFAULT (0),
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_users_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT uq_users_username UNIQUE (username)
);
GO

IF COL_LENGTH(N'dbo.users', N'is_admin') IS NULL
    ALTER TABLE dbo.users ADD is_admin BIT NOT NULL CONSTRAINT df_users_is_admin DEFAULT (0);
GO

IF COL_LENGTH(N'dbo.users', N'phone') IS NULL
    ALTER TABLE dbo.users ADD phone VARCHAR(20) NULL;
GO

IF COL_LENGTH(N'dbo.users', N'unit_id') IS NULL
    ALTER TABLE dbo.users ADD unit_id INT NULL CONSTRAINT fk_users_unit FOREIGN KEY REFERENCES dbo.org_units (id);
GO

IF COL_LENGTH(N'dbo.users', N'is_unit_head') IS NULL
    ALTER TABLE dbo.users ADD is_unit_head BIT NOT NULL CONSTRAINT df_users_is_unit_head DEFAULT (0);
GO

IF COL_LENGTH(N'dbo.users', N'approval_status') IS NULL
    ALTER TABLE dbo.users ADD approval_status VARCHAR(20) NOT NULL CONSTRAINT df_users_approval_status DEFAULT ('approved');
GO

IF OBJECT_ID(N'dbo.system_settings', N'U') IS NULL
CREATE TABLE dbo.system_settings (
    [key] VARCHAR(100) NOT NULL,
    value NVARCHAR(1000) NOT NULL,
    CONSTRAINT pk_system_settings PRIMARY KEY ([key])
);
GO

IF OBJECT_ID(N'dbo.login_logs', N'U') IS NULL
CREATE TABLE dbo.login_logs (
    id INT IDENTITY(1,1) NOT NULL,
    user_id INT NULL,
    username VARCHAR(50) NOT NULL,
    success BIT NOT NULL,
    reason NVARCHAR(200) NULL,
    ip_address VARCHAR(64) NULL,
    user_agent NVARCHAR(300) NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_login_logs_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_login_logs PRIMARY KEY (id),
    CONSTRAINT fk_login_logs_user FOREIGN KEY (user_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.friendships', N'U') IS NULL
CREATE TABLE dbo.friendships (
    id INT IDENTITY(1,1) NOT NULL,
    requester_id INT NOT NULL,
    addressee_id INT NOT NULL,
    status VARCHAR(20) NOT NULL CONSTRAINT df_friendships_status DEFAULT ('pending'),
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_friendships_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_friendships PRIMARY KEY (id),
    CONSTRAINT uq_friend_pair UNIQUE (requester_id, addressee_id),
    CONSTRAINT fk_friendships_requester FOREIGN KEY (requester_id) REFERENCES dbo.users (id),
    CONSTRAINT fk_friendships_addressee FOREIGN KEY (addressee_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.meetings', N'U') IS NULL
CREATE TABLE dbo.meetings (
    id INT IDENTITY(1,1) NOT NULL,
    code VARCHAR(64) NOT NULL,
    title NVARCHAR(200) NOT NULL,
    host_id INT NOT NULL,
    scheduled_start DATETIMEOFFSET NULL,
    is_direct BIT NOT NULL CONSTRAINT df_meetings_is_direct DEFAULT (0),
    is_active BIT NOT NULL CONSTRAINT df_meetings_is_active DEFAULT (1),
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meetings_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_meetings PRIMARY KEY (id),
    CONSTRAINT uq_meetings_code UNIQUE (code),
    CONSTRAINT fk_meetings_host FOREIGN KEY (host_id) REFERENCES dbo.users (id)
);
GO

IF COL_LENGTH(N'dbo.meetings', N'ended_at') IS NULL
    ALTER TABLE dbo.meetings ADD ended_at DATETIMEOFFSET NULL;
GO

IF COL_LENGTH(N'dbo.meetings', N'started_at') IS NULL
    ALTER TABLE dbo.meetings ADD started_at DATETIMEOFFSET NULL;
GO

IF OBJECT_ID(N'dbo.meeting_invites', N'U') IS NULL
CREATE TABLE dbo.meeting_invites (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    user_id INT NOT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meeting_invites_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_meeting_invites PRIMARY KEY (id),
    CONSTRAINT uq_meeting_invite UNIQUE (meeting_id, user_id),
    CONSTRAINT fk_meeting_invites_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_meeting_invites_user FOREIGN KEY (user_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.meeting_participants', N'U') IS NULL
CREATE TABLE dbo.meeting_participants (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    user_id INT NOT NULL,
    joined_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meeting_participants_joined_at DEFAULT (SYSDATETIMEOFFSET()),
    left_at DATETIMEOFFSET NULL,
    CONSTRAINT pk_meeting_participants PRIMARY KEY (id),
    CONSTRAINT fk_meeting_participants_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_meeting_participants_user FOREIGN KEY (user_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.join_requests', N'U') IS NULL
CREATE TABLE dbo.join_requests (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    requester_id INT NOT NULL,
    status VARCHAR(20) NOT NULL CONSTRAINT df_join_requests_status DEFAULT ('pending'),
    decided_by_id INT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_join_requests_created_at DEFAULT (SYSDATETIMEOFFSET()),
    decided_at DATETIMEOFFSET NULL,
    CONSTRAINT pk_join_requests PRIMARY KEY (id),
    CONSTRAINT fk_join_requests_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_join_requests_requester FOREIGN KEY (requester_id) REFERENCES dbo.users (id),
    CONSTRAINT fk_join_requests_decided_by FOREIGN KEY (decided_by_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.recordings', N'U') IS NULL
CREATE TABLE dbo.recordings (
    id INT IDENTITY(1,1) NOT NULL,
    kind VARCHAR(10) NOT NULL CONSTRAINT df_recordings_kind DEFAULT ('meeting'),
    meeting_id INT NULL,
    title NVARCHAR(200) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL CONSTRAINT df_recordings_status DEFAULT ('recording'),
    started_by INT NOT NULL,
    started_at DATETIMEOFFSET NOT NULL CONSTRAINT df_recordings_started_at DEFAULT (SYSDATETIMEOFFSET()),
    ended_at DATETIMEOFFSET NULL,
    size_bytes BIGINT NOT NULL CONSTRAINT df_recordings_size_bytes DEFAULT (0),
    duration_seconds INT NOT NULL CONSTRAINT df_recordings_duration_seconds DEFAULT (0),
    CONSTRAINT pk_recordings PRIMARY KEY (id),
    CONSTRAINT fk_recordings_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_recordings_started_by FOREIGN KEY (started_by) REFERENCES dbo.users (id)
);
GO

IF COL_LENGTH(N'dbo.recordings', N'title') IS NULL
    ALTER TABLE dbo.recordings ADD title NVARCHAR(200) NOT NULL CONSTRAINT df_recordings_title DEFAULT ('');
GO

UPDATE r SET r.title = m.title
FROM dbo.recordings r
JOIN dbo.meetings m ON m.id = r.meeting_id
WHERE r.title = '';
GO

IF COL_LENGTH(N'dbo.recordings', N'started_at') IS NULL
    ALTER TABLE dbo.recordings ADD started_at DATETIMEOFFSET NOT NULL CONSTRAINT df_recordings_started_at DEFAULT (SYSDATETIMEOFFSET());
GO

IF COL_LENGTH(N'dbo.recordings', N'ended_at') IS NULL
    ALTER TABLE dbo.recordings ADD ended_at DATETIMEOFFSET NULL;
GO

IF COL_LENGTH(N'dbo.recordings', N'size_bytes') IS NULL
    ALTER TABLE dbo.recordings ADD size_bytes BIGINT NOT NULL CONSTRAINT df_recordings_size_bytes DEFAULT (0);
GO

IF COL_LENGTH(N'dbo.recordings', N'duration_seconds') IS NULL
    ALTER TABLE dbo.recordings ADD duration_seconds INT NOT NULL CONSTRAINT df_recordings_duration_seconds DEFAULT (0);
GO

IF COL_LENGTH(N'dbo.recordings', N'egress_id') IS NOT NULL
    ALTER TABLE dbo.recordings DROP COLUMN egress_id;
GO

IF COL_LENGTH(N'dbo.recordings', N'kind') IS NULL
    ALTER TABLE dbo.recordings ADD kind VARCHAR(10) NOT NULL CONSTRAINT df_recordings_kind DEFAULT ('meeting');
GO

IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'dbo.recordings') AND name = N'meeting_id' AND is_nullable = 0)
    ALTER TABLE dbo.recordings ALTER COLUMN meeting_id INT NULL;
GO

IF OBJECT_ID(N'dbo.chat_messages', N'U') IS NULL
CREATE TABLE dbo.chat_messages (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    sender_id INT NOT NULL,
    sender_name NVARCHAR(100) NOT NULL,
    text NVARCHAR(1000) NOT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_chat_messages_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_chat_messages PRIMARY KEY (id),
    CONSTRAINT fk_chat_messages_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_chat_messages_sender FOREIGN KEY (sender_id) REFERENCES dbo.users (id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_org_units_parent_id' AND object_id = OBJECT_ID(N'dbo.org_units'))
    CREATE INDEX ix_org_units_parent_id ON dbo.org_units (parent_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_users_unit_id' AND object_id = OBJECT_ID(N'dbo.users'))
    CREATE INDEX ix_users_unit_id ON dbo.users (unit_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_login_logs_user_id' AND object_id = OBJECT_ID(N'dbo.login_logs'))
    CREATE INDEX ix_login_logs_user_id ON dbo.login_logs (user_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_login_logs_username' AND object_id = OBJECT_ID(N'dbo.login_logs'))
    CREATE INDEX ix_login_logs_username ON dbo.login_logs (username);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_login_logs_created_at' AND object_id = OBJECT_ID(N'dbo.login_logs'))
    CREATE INDEX ix_login_logs_created_at ON dbo.login_logs (created_at);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_friendships_requester_id' AND object_id = OBJECT_ID(N'dbo.friendships'))
    CREATE INDEX ix_friendships_requester_id ON dbo.friendships (requester_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_friendships_addressee_id' AND object_id = OBJECT_ID(N'dbo.friendships'))
    CREATE INDEX ix_friendships_addressee_id ON dbo.friendships (addressee_id);
GO

IF OBJECT_ID(N'dbo.user_sessions', N'U') IS NULL
CREATE TABLE dbo.user_sessions (
    id INT IDENTITY(1,1) NOT NULL,
    user_id INT NOT NULL,
    ip_address VARCHAR(64) NULL,
    user_agent NVARCHAR(300) NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_user_sessions_created_at DEFAULT (SYSDATETIMEOFFSET()),
    last_seen_at DATETIMEOFFSET NOT NULL CONSTRAINT df_user_sessions_last_seen_at DEFAULT (SYSDATETIMEOFFSET()),
    revoked_at DATETIMEOFFSET NULL,
    revoke_reason VARCHAR(20) NULL,
    CONSTRAINT pk_user_sessions PRIMARY KEY (id),
    CONSTRAINT fk_user_sessions_user FOREIGN KEY (user_id) REFERENCES dbo.users (id) ON DELETE CASCADE
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_user_sessions_user_id' AND object_id = OBJECT_ID(N'dbo.user_sessions'))
    CREATE INDEX ix_user_sessions_user_id ON dbo.user_sessions (user_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meetings_host_id' AND object_id = OBJECT_ID(N'dbo.meetings'))
    CREATE INDEX ix_meetings_host_id ON dbo.meetings (host_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_invites_meeting_id' AND object_id = OBJECT_ID(N'dbo.meeting_invites'))
    CREATE INDEX ix_meeting_invites_meeting_id ON dbo.meeting_invites (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_invites_user_id' AND object_id = OBJECT_ID(N'dbo.meeting_invites'))
    CREATE INDEX ix_meeting_invites_user_id ON dbo.meeting_invites (user_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_participants_meeting_id' AND object_id = OBJECT_ID(N'dbo.meeting_participants'))
    CREATE INDEX ix_meeting_participants_meeting_id ON dbo.meeting_participants (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_participants_user_id' AND object_id = OBJECT_ID(N'dbo.meeting_participants'))
    CREATE INDEX ix_meeting_participants_user_id ON dbo.meeting_participants (user_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_join_requests_meeting_id' AND object_id = OBJECT_ID(N'dbo.join_requests'))
    CREATE INDEX ix_join_requests_meeting_id ON dbo.join_requests (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_join_requests_requester_id' AND object_id = OBJECT_ID(N'dbo.join_requests'))
    CREATE INDEX ix_join_requests_requester_id ON dbo.join_requests (requester_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_recordings_meeting_id' AND object_id = OBJECT_ID(N'dbo.recordings'))
    CREATE INDEX ix_recordings_meeting_id ON dbo.recordings (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_chat_messages_meeting_id' AND object_id = OBJECT_ID(N'dbo.chat_messages'))
    CREATE INDEX ix_chat_messages_meeting_id ON dbo.chat_messages (meeting_id);
GO

IF COL_LENGTH(N'dbo.meetings', N'lock_mic') IS NULL
    ALTER TABLE dbo.meetings ADD lock_mic BIT NOT NULL CONSTRAINT df_meetings_lock_mic DEFAULT 0;
GO

IF COL_LENGTH(N'dbo.meetings', N'lock_camera') IS NULL
    ALTER TABLE dbo.meetings ADD lock_camera BIT NOT NULL CONSTRAINT df_meetings_lock_camera DEFAULT 0;
GO

IF COL_LENGTH(N'dbo.meetings', N'lock_screen') IS NULL
    ALTER TABLE dbo.meetings ADD lock_screen BIT NOT NULL CONSTRAINT df_meetings_lock_screen DEFAULT 0;
GO

IF COL_LENGTH(N'dbo.meetings', N'lock_chat') IS NULL
    ALTER TABLE dbo.meetings ADD lock_chat BIT NOT NULL CONSTRAINT df_meetings_lock_chat DEFAULT 0;
GO

IF COL_LENGTH(N'dbo.meeting_participants', N'blocked_sources') IS NULL
    ALTER TABLE dbo.meeting_participants ADD blocked_sources VARCHAR(100) NOT NULL CONSTRAINT df_meeting_participants_blocked_sources DEFAULT '';
GO

IF OBJECT_ID(N'dbo.meeting_series', N'U') IS NULL
CREATE TABLE dbo.meeting_series (
    id INT IDENTITY(1,1) NOT NULL,
    host_id INT NOT NULL,
    title NVARCHAR(200) NOT NULL,
    weekdays VARCHAR(20) NOT NULL,
    start_time VARCHAR(5) NOT NULL,
    start_date VARCHAR(10) NOT NULL,
    end_date VARCHAR(10) NULL,
    is_active BIT NOT NULL CONSTRAINT df_meeting_series_is_active DEFAULT 1,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meeting_series_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_meeting_series PRIMARY KEY (id),
    CONSTRAINT fk_meeting_series_host FOREIGN KEY (host_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.meeting_series_invites', N'U') IS NULL
CREATE TABLE dbo.meeting_series_invites (
    id INT IDENTITY(1,1) NOT NULL,
    series_id INT NOT NULL,
    user_id INT NOT NULL,
    CONSTRAINT pk_meeting_series_invites PRIMARY KEY (id),
    CONSTRAINT uq_series_invite UNIQUE (series_id, user_id),
    CONSTRAINT fk_meeting_series_invites_series FOREIGN KEY (series_id) REFERENCES dbo.meeting_series (id) ON DELETE CASCADE,
    CONSTRAINT fk_meeting_series_invites_user FOREIGN KEY (user_id) REFERENCES dbo.users (id)
);
GO

IF COL_LENGTH(N'dbo.meetings', N'series_id') IS NULL
    ALTER TABLE dbo.meetings ADD series_id INT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'fk_meetings_series')
    ALTER TABLE dbo.meetings ADD CONSTRAINT fk_meetings_series FOREIGN KEY (series_id) REFERENCES dbo.meeting_series (id) ON DELETE SET NULL;
GO

IF COL_LENGTH(N'dbo.meetings', N'reminded_at') IS NULL
    ALTER TABLE dbo.meetings ADD reminded_at DATETIMEOFFSET NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meetings_series_id' AND object_id = OBJECT_ID(N'dbo.meetings'))
    CREATE INDEX ix_meetings_series_id ON dbo.meetings (series_id);
GO

IF OBJECT_ID(N'dbo.meeting_notes', N'U') IS NULL
CREATE TABLE dbo.meeting_notes (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    author_id INT NOT NULL,
    text NVARCHAR(2000) NOT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meeting_notes_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_meeting_notes PRIMARY KEY (id),
    CONSTRAINT fk_meeting_notes_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_meeting_notes_author FOREIGN KEY (author_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.meeting_minutes', N'U') IS NULL
CREATE TABLE dbo.meeting_minutes (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    summary NVARCHAR(4000) NOT NULL CONSTRAINT df_meeting_minutes_summary DEFAULT N'',
    discussion NVARCHAR(4000) NOT NULL CONSTRAINT df_meeting_minutes_discussion DEFAULT N'',
    decisions NVARCHAR(4000) NOT NULL CONSTRAINT df_meeting_minutes_decisions DEFAULT N'',
    updated_by_id INT NULL,
    updated_at DATETIMEOFFSET NOT NULL CONSTRAINT df_meeting_minutes_updated_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_meeting_minutes PRIMARY KEY (id),
    CONSTRAINT uq_meeting_minutes_meeting UNIQUE (meeting_id),
    CONSTRAINT fk_meeting_minutes_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_meeting_minutes_updater FOREIGN KEY (updated_by_id) REFERENCES dbo.users (id)
);
GO

IF OBJECT_ID(N'dbo.minute_actions', N'U') IS NULL
CREATE TABLE dbo.minute_actions (
    id INT IDENTITY(1,1) NOT NULL,
    minutes_id INT NOT NULL,
    position INT NOT NULL CONSTRAINT df_minute_actions_position DEFAULT 0,
    task NVARCHAR(500) NOT NULL,
    owner NVARCHAR(100) NOT NULL CONSTRAINT df_minute_actions_owner DEFAULT N'',
    due_date VARCHAR(10) NOT NULL CONSTRAINT df_minute_actions_due_date DEFAULT '',
    done BIT NOT NULL CONSTRAINT df_minute_actions_done DEFAULT 0,
    CONSTRAINT pk_minute_actions PRIMARY KEY (id),
    CONSTRAINT fk_minute_actions_minutes FOREIGN KEY (minutes_id) REFERENCES dbo.meeting_minutes (id) ON DELETE CASCADE
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_notes_meeting_id' AND object_id = OBJECT_ID(N'dbo.meeting_notes'))
    CREATE INDEX ix_meeting_notes_meeting_id ON dbo.meeting_notes (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_notes_author_id' AND object_id = OBJECT_ID(N'dbo.meeting_notes'))
    CREATE INDEX ix_meeting_notes_author_id ON dbo.meeting_notes (author_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_minute_actions_minutes_id' AND object_id = OBJECT_ID(N'dbo.minute_actions'))
    CREATE INDEX ix_minute_actions_minutes_id ON dbo.minute_actions (minutes_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_series_host_id' AND object_id = OBJECT_ID(N'dbo.meeting_series'))
    CREATE INDEX ix_meeting_series_host_id ON dbo.meeting_series (host_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_meeting_series_invites_user_id' AND object_id = OBJECT_ID(N'dbo.meeting_series_invites'))
    CREATE INDEX ix_meeting_series_invites_user_id ON dbo.meeting_series_invites (user_id);
GO


IF OBJECT_ID(N'dbo.login_failures', N'U') IS NULL
CREATE TABLE dbo.login_failures (
    id INT IDENTITY(1,1) NOT NULL,
    [key] NVARCHAR(200) NOT NULL,
    failed_at DATETIMEOFFSET NOT NULL CONSTRAINT df_login_failures_failed_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_login_failures PRIMARY KEY (id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_login_failures_key' AND object_id = OBJECT_ID(N'dbo.login_failures'))
    CREATE INDEX ix_login_failures_key ON dbo.login_failures ([key], failed_at);
GO
