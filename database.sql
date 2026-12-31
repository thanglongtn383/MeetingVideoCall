IF DB_ID(N'MeetingDB') IS NULL
    CREATE DATABASE [MeetingDB] COLLATE Latin1_General_100_CI_AI;
GO

USE [MeetingDB];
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

IF OBJECT_ID(N'dbo.recordings', N'U') IS NULL
CREATE TABLE dbo.recordings (
    id INT IDENTITY(1,1) NOT NULL,
    meeting_id INT NOT NULL,
    egress_id VARCHAR(100) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL CONSTRAINT df_recordings_status DEFAULT ('recording'),
    started_by INT NOT NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT df_recordings_created_at DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT pk_recordings PRIMARY KEY (id),
    CONSTRAINT fk_recordings_meeting FOREIGN KEY (meeting_id) REFERENCES dbo.meetings (id) ON DELETE CASCADE,
    CONSTRAINT fk_recordings_started_by FOREIGN KEY (started_by) REFERENCES dbo.users (id)
);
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

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_friendships_requester_id' AND object_id = OBJECT_ID(N'dbo.friendships'))
    CREATE INDEX ix_friendships_requester_id ON dbo.friendships (requester_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_friendships_addressee_id' AND object_id = OBJECT_ID(N'dbo.friendships'))
    CREATE INDEX ix_friendships_addressee_id ON dbo.friendships (addressee_id);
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

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_recordings_meeting_id' AND object_id = OBJECT_ID(N'dbo.recordings'))
    CREATE INDEX ix_recordings_meeting_id ON dbo.recordings (meeting_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_chat_messages_meeting_id' AND object_id = OBJECT_ID(N'dbo.chat_messages'))
    CREATE INDEX ix_chat_messages_meeting_id ON dbo.chat_messages (meeting_id);
GO
