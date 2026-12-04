-- WIT Student Registration: Azure SQL Database schema (T-SQL)
--
-- Step 1 of 2. Run ONCE on the new, empty database as the server's Microsoft Entra
-- administrator (an administrative identity, never the web app). The registration
-- app does not create or change tables in production (AUTO_CREATE_TABLES is off),
-- and its managed identity receives data permissions only (step 2:
-- azure-sql-app-user.sql).
--
-- Not yet executed against any Azure resource. Columns, types and constraints must
-- match registration-app/models.py; registration-app/tests/test_database.py checks
-- this at the DDL level, not on a live database.
--
-- NVARCHAR stores Unicode names. submission_key holds a SHA-256 hex string (ASCII),
-- so VARCHAR is enough. created_at is a DATETIMEOFFSET in UTC (+00:00); the app
-- always supplies it, the default only covers rows inserted by hand.
-- The script is safe to run again: it does nothing if the table already exists.
-- It is a single batch (no GO separators), so it runs unchanged in the Azure portal's
-- Query editor, in sqlcmd and in SQL Server Management Studio.

IF OBJECT_ID(N'dbo.registrations', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.registrations (
        id              INT IDENTITY(1,1) NOT NULL
                        CONSTRAINT PK_registrations PRIMARY KEY,
        reference       NVARCHAR(20)  NOT NULL
                        CONSTRAINT UQ_registrations_reference UNIQUE,
        -- One row per registration form: concurrent copies of a form are refused here
        submission_key  VARCHAR(64)   NOT NULL
                        CONSTRAINT UQ_registrations_submission_key UNIQUE,
        first_name      NVARCHAR(100) NOT NULL,
        last_name       NVARCHAR(100) NOT NULL,
        email           NVARCHAR(254) NOT NULL,
        campus          NVARCHAR(50)  NOT NULL,
        school          NVARCHAR(50)  NOT NULL,
        program         NVARCHAR(100) NOT NULL,
        created_at      DATETIMEOFFSET NOT NULL
                        CONSTRAINT DF_registrations_created_at
                        DEFAULT TODATETIMEOFFSET(SYSUTCDATETIME(), 0)
    );
END;

-- Verification (read-only): the table, its columns and its constraints
SELECT name, type_name(user_type_id) AS data_type, max_length, is_nullable
FROM sys.columns
WHERE object_id = OBJECT_ID(N'dbo.registrations')
ORDER BY column_id;

SELECT name, type_desc
FROM sys.objects
WHERE parent_object_id = OBJECT_ID(N'dbo.registrations')
ORDER BY name;
